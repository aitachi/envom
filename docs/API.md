# API文档

企业微信智能运维助手系统的API接口文档。

## 基础信息

- **Base URL**: `http://localhost:8080`
- **Content-Type**: `application/json`
- **API版本**: v1.0

## 健康检查

### 系统健康检查

检查系统整体健康状态。

**请求**
```
GET /health
```

**响应**
```json
{
  "status": "healthy",
  "timestamp": "2024-03-24 12:00:00",
  "components": {
    "database": {
      "name": "database",
      "status": "healthy",
      "message": "数据库连接正常",
      "response_time_ms": 5.2
    },
    "ai_service": {
      "name": "ai_service",
      "status": "healthy",
      "message": "AI服务连接正常"
    },
    "filesystem": {
      "name": "filesystem",
      "status": "healthy",
      "message": "文件系统检查通过"
    }
  },
  "summary": {
    "total": 3,
    "healthy": 3,
    "degraded": 0,
    "unhealthy": 0,
    "unknown": 0
  }
}
```

### 就绪探针

Kubernetes就绪探针端点。

**请求**
```
GET /ready
```

**响应**
```json
{
  "status": "ready",
  "timestamp": "2024-03-24 12:00:00"
}
```

### 存活探针

Kubernetes存活探针端点。

**请求**
```
GET /live
```

**响应**
```json
{
  "status": "alive",
  "timestamp": "2024-03-24 12:00:00"
}
```

### 详细健康检查

获取所有组件的详细健康状态。

**请求**
```
GET /api/health/detail
```

**响应**
```json
{
  "status": "healthy",
  "timestamp": "2024-03-24 12:00:00",
  "components": { ... },
  "summary": { ... }
}
```

### 组件健康检查

检查单个组件的健康状态。

**请求**
```
GET /api/health/components/{component_name}
```

**参数**
- `component_name`: 组件名称 (database, ai_service, filesystem, etc.)

**响应**
```json
{
  "name": "database",
  "status": "healthy",
  "message": "数据库连接正常",
  "response_time_ms": 5.2,
  "details": {},
  "last_check": "2024-03-24 12:00:00"
}
```

## 巡检API

### 内存巡检

执行内存巡检任务。

**请求**
```
POST /api/inspection/memory
Content-Type: application/json

{
  "ip_list": ["192.168.1.1", "192.168.1.2"],
  "memory_threshold": 80
}
```

**参数**
- `ip_list`: 可选，要巡检的IP列表
- `memory_threshold`: 可选，内存阈值百分比，默认80

**响应**
```json
{
  "success": true,
  "message": "内存巡检完成，共处理2台服务器",
  "timestamp": "2024-03-24 12:00:00",
  "output_file": "/path/to/memory_inspection.json",
  "successful_count": 2,
  "failed_count": 0,
  "no_permission_count": 0
}
```

### 磁盘巡检

执行磁盘巡检任务。

**请求**
```
POST /api/inspection/disk
Content-Type: application/json

{
  "ip_list": ["192.168.1.1", "192.168.1.2"],
  "disk_threshold": 85
}
```

**参数**
- `ip_list`: 可选，要巡检的IP列表
- `disk_threshold`: 可选，磁盘阈值百分比，默认85

**响应**
```json
{
  "success": true,
  "message": "磁盘巡检完成，共处理2台服务器",
  "timestamp": "2024-03-24 12:00:00",
  "output_file": "/path/to/disk_inspection.json",
  "successful_count": 2,
  "failed_count": 0,
  "no_permission_count": 0
}
```

### 系统巡检

执行系统状态巡检。

**请求**
```
POST /api/inspection/system
Content-Type: application/json

{
  "memory_threshold": 70,
  "disk_threshold": 80,
  "hours": 6
}
```

**参数**
- `memory_threshold`: 可选，内存阈值百分比，默认70
- `disk_threshold`: 可选，磁盘阈值百分比，默认80
- `hours`: 可选，查询时间范围（小时），默认6

**响应**
```json
{
  "success": true,
  "message": "全系统状态巡检完成",
  "timestamp": "2024-03-24 12:00:00",
  "output_file": "/path/to/system.json",
  "data": {
    "generation_time": "2024-03-24 12:00:00",
    "abnormal_memory_ips": ["192.168.1.1"],
    "abnormal_disk_ips": [],
    "server_monitoring": { ... }
  }
}
```

### 完整巡检

执行完整的系统巡检流程。

**请求**
```
POST /api/inspection/full
```

**响应**
```json
{
  "success": true,
  "message": "完整巡检完成",
  "timestamp": "2024-03-24 12:00:00",
  "results": {
    "system": { ... },
    "memory": { ... },
    "disk": { ... },
    "hardware_summary": "..."
  }
}
```

## 聊天API

### 发送消息

发送聊天消息到AI代理。

**请求**
```
POST /api/chat
Content-Type: application/json

{
  "message": "帮我检查192.168.1.1服务器的内存使用情况"
}
```

**参数**
- `message`: 用户消息内容

**响应**
```json
{
  "success": true,
  "response": "根据巡检结果，192.168.1.1服务器内存使用率为75%，属于正常范围。",
  "timestamp": "2024-03-24 12:00:00"
}
```

### 获取聊天日志

获取聊天历史记录。

**请求**
```
GET /api/chat/logs
```

**响应**
```json
{
  "logs": [
    {
      "type": "user",
      "content": "帮我检查服务器状态",
      "timestamp": "12:00:00"
    },
    {
      "type": "assistant",
      "content": "正在检查...",
      "timestamp": "12:00:01"
    }
  ]
}
```

## 服务管理API

### 切换服务状态

启动或停止指定服务。

**请求**
```
POST /api/service/{service_name}/toggle
```

**参数**
- `service_name`: 服务名称 (mcp, scheduler, chat)

**响应**
```json
{
  "success": true,
  "status": "started"
}
```

### 获取服务状态

获取所有服务的运行状态。

**请求**
```
GET /api/service/status
```

**响应**
```json
{
  "mcp": {
    "running": true
  },
  "scheduler": {
    "running": true
  },
  "chat": {
    "running": false
  }
}
```

## 数据API

### 获取倒计时

获取定时任务的下次执行时间倒计时。

**请求**
```
GET /api/countdown
```

**响应**
```json
{
  "005": {
    "seconds": 3600,
    "name": "完整巡检流程"
  },
  "007": {
    "seconds": 3000,
    "name": "日报生成"
  }
}
```

### 获取AI分析报告

获取硬件摘要AI分析报告。

**请求**
```
GET /api/analysis-report
```

**响应**
```json
{
  "success": true,
  "content": "根据巡检数据分析...",
  "timestamp": "2024-03-24 12:00:00"
}
```

### 获取文件

获取指定文件的内容。

**请求**
```
GET /api/file/{filename}
```

**参数**
- `filename`: 文件名称

**响应**
```
文件内容 (text/plain)
```

### 获取服务日志

获取服务日志。

**请求**
```
GET /api/service/logs/{filename}?since=0
```

**参数**
- `filename`: 日志文件名
- `since`: 可选，起始时间偏移（秒）

**响应**
```json
{
  "logs": []
}
```

## WebSocket

### 连接端点

建立WebSocket连接获取实时日志。

**连接**
```
WS /ws
```

**消息格式**
```json
{
  "type": "log|chat_message|service_status",
  "data": { ... },
  "timestamp": "2024-03-24 12:00:00"
}
```

**Ping/Pong**
```json
// 客户端发送
{"type": "ping"}

// 服务器响应
{"type": "pong"}
```

## 错误响应

所有API在出错时返回以下格式：

```json
{
  "success": false,
  "error": "错误描述",
  "timestamp": "2024-03-24 12:00:00"
}
```

### HTTP状态码

- `200 OK`: 请求成功
- `400 Bad Request`: 请求参数错误
- `404 Not Found`: 资源不存在
- `500 Internal Server Error`: 服务器内部错误

## 示例代码

### Python示例

```python
import requests

# 健康检查
response = requests.get('http://localhost:8080/health')
print(response.json())

# 内存巡检
response = requests.post(
    'http://localhost:8080/api/inspection/memory',
    json={'ip_list': ['192.168.1.1']}
)
print(response.json())

# 发送消息
response = requests.post(
    'http://localhost:8080/api/chat',
    json={'message': '服务器状态如何？'}
)
print(response.json())
```

### cURL示例

```bash
# 健康检查
curl http://localhost:8080/health

# 内存巡检
curl -X POST http://localhost:8080/api/inspection/memory \
  -H "Content-Type: application/json" \
  -d '{"ip_list": ["192.168.1.1"]}'

# 获取服务状态
curl http://localhost:8080/api/service/status
```

---

**API版本**: v1.0
**最后更新**: 2024-03-24
