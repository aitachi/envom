# 系统架构文档

本文档描述企业微信智能运维助手系统的架构设计。

## 目录

- [架构概述](#架构概述)
- [分层架构](#分层架构)
- [核心模块](#核心模块)
- [数据流](#数据流)
- [异步处理](#异步处理)
- [扩展性设计](#扩展性设计)

## 架构概述

系统采用分层架构设计，分为以下几个层次：

```
┌─────────────────────────────────────────────────────────────┐
│                        表现层                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ Web Dashboard│  │  WeChat Bot │  │  API Gateway│         │
│  │  (FastAPI)  │  │   (企业微信) │  │  (REST/WebSocket)   │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
├─────────────────────────────────────────────────────────────┤
│                        服务层                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ 巡检服务    │  │  报告服务   │  │  监控服务   │         │
│  │ Inspection  │  │   Report    │  │  Monitoring │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ 聊天代理    │  │  调度器     │  │  MCP服务器  │         │
│  │ ChatAgent   │  │  Scheduler  │  │  MCP Server │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
├─────────────────────────────────────────────────────────────┤
│                        工具层                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ 异步SSH池   │  │  HTTP客户端 │  │  健康检查   │         │
│  │ AsyncSSHPool│  │  HTTPClient │  │  HealthCheck│         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ 数据库池    │  │  数据验证   │  │  异常处理   │         │
│  │ DB Pool     │  │  Schemas    │  │  Exceptions │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
├─────────────────────────────────────────────────────────────┤
│                        数据层                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │   MySQL     │  │  文件存储   │  │  Redis缓存  │         │
│  │  Database   │  │  File Store │  │   Cache     │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
├─────────────────────────────────────────────────────────────┤
│                      外部系统                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │  服务器集群 │  │  企业微信   │  │  AI分析引擎 │         │
│  │   Servers   │  │  WeChat     │  │  AI Service │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
└─────────────────────────────────────────────────────────────┘
```

## 分层架构

### 1. 表现层 (Presentation Layer)

负责用户交互和数据展示。

#### Web服务器 (web_server.py)
- **框架**: FastAPI
- **功能**:
  - RESTful API端点
  - WebSocket实时通信
  - 健康检查端点
  - 静态文件服务

#### 企业微信集成
- **消息接收**: 接收企业微信消息
- **消息发送**: 发送告警和报告
- **事件处理**: 处理企业微信事件

### 2. 服务层 (Service Layer)

业务逻辑实现层。

#### 巡检服务
```
services/
├── system_inspection_service.py    # 系统巡检
├── memory_inspection_service.py    # 内存巡检
├── disk_inspection_service.py      # 磁盘巡检
└── full_inspection.py              # 完整巡检
```

#### 报告服务
```
services/base/
├── daily_report_service.py         # 日报生成
├── weekly_report_service.py        # 周报生成
└── platform_monitoring_service.py  # 平台监控
```

### 3. 工具层 (Utility Layer)

提供通用功能和基础设施。

#### 异步SSH连接池 (async_ssh_client.py)

```python
class AsyncSSHPool:
    """异步SSH连接池"""

    async def execute_on_host(host, command)
    async def execute_on_hosts(hosts, command)
    async def batch_execute(tasks)
```

**特点**:
- 使用线程池包装同步SSH操作
- 支持并发执行
- 自动连接管理
- 上下文管理器支持

#### HTTP客户端 (http_client.py)

```python
class LLMClient:
    """AI服务HTTP客户端"""

    async def chat(request) -> ChatResponse
    async def stream_chat(request)
    async def test_connection()
```

#### 健康检查 (health.py)

```python
class HealthChecker:
    """健康检查器"""

    def register_component(name, check_func)
    async def check_all()
    async def check_component(name)
```

### 4. 数据层 (Data Layer)

数据持久化和访问。

#### 数据库连接池 (database_pool.py)

```python
class DatabasePool:
    """数据库连接池"""

    def get_connection()
    def execute_query(sql, params)
    def close()
```

## 核心模块

### 1. 异步SSH处理

**设计目标**: 实现高效的服务器巡检

**实现方案**:
```python
# 使用线程池在异步上下文中执行同步SSH操作
loop = asyncio.get_event_loop()
await loop.run_in_executor(executor, _connect)
```

**并发控制**:
```python
# 使用信号量控制并发数
semaphore = asyncio.Semaphore(max_concurrency)

async def _execute_with_limit(host):
    async with semaphore:
        return await pool.execute_on_host(host, command)
```

### 2. 配置管理

**统一配置类** (config/settings.py):

```python
class DatabaseConfig:
    HOST = get_env('DB_HOST', 'localhost')
    PORT = get_env_int('DB_PORT', 3306)

class SSHConfig:
    CONNECT_TIMEOUT = get_env_int('SSH_CONNECT_TIMEOUT', 15)
    COMMAND_TIMEOUT = get_env_int('SSH_COMMAND_TIMEOUT', 30)
```

### 3. 数据验证

**Pydantic模型** (utils/schemas.py):

```python
class ChatRequest(BaseModel):
    messages: List[Message]
    model: str = 'gpt-3.5-turbo'
    temperature: float = 0.7

class InspectionRequest(BaseModel):
    inspection_type: str
    ip_list: List[str]
```

### 4. 异常处理

**统一异常** (utils/exceptions.py):

```python
class BaseEnvomException(Exception):
    """基础异常"""

class SSHConnectionError(BaseEnvomException):
    """SSH连接错误"""

class HTTPClientError(BaseEnvomException):
    """HTTP客户端错误"""
```

## 数据流

### 巡检流程数据流

```
┌──────────────┐
│ Scheduler    │ 触发定时任务
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ System       │ 查询异常服务器
│ Inspection   │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ SSH Pool     │ 并发SSH执行
│              │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ Parse        │ 解析巡检结果
│ Results      │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ Save to      │ 保存结果
│ File/DB      │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ WeChat/Alert │ 发送通知
│              │
└──────────────┘
```

### 聊天交互数据流

```
┌──────────────┐
│ User Message │ 用户消息
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ ChatAgent    │ 消息路由
└──────┬───────┘
       │
       ├─> MCP Protocol  ─> MCP Server
       │
       ├─> Service Call  ─> 巡检服务
       │
       └─> AI Analysis   ─> LLM API
                            │
                            ▼
                      ┌─────────┐
                      │ Response │
                      └─────────┘
```

## 异步处理

### 异步SSH执行

```python
# 并发执行多个SSH命令
async def inspect_server(ip):
    commands = [
        'free -h',
        'df -h',
        'uptime'
    ]
    tasks = [pool.execute_on_host(ip, cmd) for cmd in commands]
    results = await asyncio.gather(*tasks)
    return results
```

### 异步数据库查询

```python
# 使用aiomysql进行异步查询
async def query_abnormal_servers():
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(sql)
            return await cursor.fetchall()
```

## 扩展性设计

### 1. 插件化架构

```python
# 巡检服务插件接口
class InspectionPlugin:
    async def inspect(self, targets: List[str]) -> Dict:
        pass

    def parse_results(self, raw_data: str) -> Dict:
        pass
```

### 2. 消息队列集成

```python
# 支持消息队列的异步任务处理
from celery import Celery

app = Celery('envom')

@app.task
def async_inspection_task(ip_list):
    # 异步执行巡检
    pass
```

### 3. 水平扩展

- **无状态服务**: Web服务器可水平扩展
- **连接池复用**: SSH和数据库连接池支持多实例
- **负载均衡**: 支持Nginx/HAProxy负载均衡

## 性能优化

### 1. 连接复用

```python
# 全局SSH连接池
_ssh_pool: Optional[AsyncSSHPool] = None

def get_ssh_pool() -> AsyncSSHPool:
    global _ssh_pool
    if _ssh_pool is None:
        _ssh_pool = AsyncSSHPool()
    return _ssh_pool
```

### 2. 缓存策略

```python
# 使用缓存减少数据库查询
from functools import lru_cache

@lru_cache(maxsize=128)
def get_ssh_config(ip: str):
    return SSHConfig.get_config(ip)
```

### 3. 批量处理

```python
# 批量执行命令
async def batch_inspection(ip_list):
    tasks = [inspect_single_server(ip) for ip in ip_list]
    results = await asyncio.gather(*tasks)
    return results
```

## 安全设计

### 1. 配置安全

- 敏感信息使用环境变量
- 密码加密存储
- SSH密钥认证支持

### 2. 访问控制

- API密钥认证
- 企业微信应用验证
- IP白名单

### 3. 数据安全

- 数据库连接加密
- 日志脱敏处理
- 定期备份

---

**文档版本**: 1.0
**最后更新**: 2024-03-24
