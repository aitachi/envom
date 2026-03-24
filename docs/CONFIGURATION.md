# 配置说明文档

本文档详细说明企业微信智能运维助手系统的各项配置。

## 目录

- [环境变量配置](#环境变量配置)
- [数据库配置](#数据库配置)
- [SSH配置](#ssh配置)
- [企业微信配置](#企业微信配置)
- [AI服务配置](#ai服务配置)
- [日志配置](#日志配置)
- [巡检配置](#巡检配置)

## 环境变量配置

### 配置文件位置

- 主配置文件: `.env` (项目根目录)
- 配置模板: `.env.example`

### 环境变量加载顺序

1. 系统环境变量
2. `.env` 文件
3. 代码中的默认值

### 基础配置

```env
# 调试模式 (生产环境设为False)
DEBUG=False

# 安全密钥 (生产环境必须修改)
SECRET_KEY=your-very-secret-key-here

# API密钥 (可选)
API_KEY=
```

## 数据库配置

### 连接参数

```env
# 数据库连接
DB_HOST=192.168.101.62
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_database_password
DB_NAME=envom
DB_CHARSET=utf8mb4

# SSL连接
DB_SSL_ENABLED=False

# 超时设置
DB_CONNECT_TIMEOUT=10
DB_READ_TIMEOUT=10
DB_WRITE_TIMEOUT=10
```

### 连接池配置

```env
# 连接池大小
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
DB_POOL_RECYCLE=3600
```

### 配置类

```python
# config/settings.py
class DatabaseConfig:
    HOST = get_env('DB_HOST', '192.168.101.62')
    PORT = get_env_int('DB_PORT', 3306)
    USER = get_env('DB_USER', 'root')
    PASSWORD = get_env('DB_PASSWORD', required=False)
    DATABASE = get_env('DB_NAME', 'envom')
    CHARSET = get_env('DB_CHARSET', 'utf8mb4')
    SSL_ENABLED = get_env_bool('DB_SSL_ENABLED', False)
    CONNECT_TIMEOUT = get_env_int('DB_CONNECT_TIMEOUT', 10)
    READ_TIMEOUT = get_env_int('DB_READ_TIMEOUT', 10)
    WRITE_TIMEOUT = get_env_int('DB_WRITE_TIMEOUT', 10)
    POOL_SIZE = get_env_int('DB_POOL_SIZE', 5)
    MAX_OVERFLOW = get_env_int('DB_MAX_OVERFLOW', 10)
    POOL_RECYCLE = get_env_int('DB_POOL_RECYCLE', 3600)
```

## SSH配置

### 单个主机配置

```env
# 格式: SSH_USER_<IP地址的点替换为下划线>
SSH_USER_192_168_10_152=root
SSH_PASSWORD_192_168_10_152=your_ssh_password
```

### 使用SSH密钥

```env
# SSH密钥文件路径 (所有主机共用)
SSH_KEY_PATH=/path/to/ssh/private_key
```

### SSH超时配置

```env
# 连接超时 (秒)
SSH_CONNECT_TIMEOUT=15

# 命令执行超时 (秒)
SSH_COMMAND_TIMEOUT=30

# 主机密钥策略 (AutoAddPolicy/RejectPolicy)
SSH_HOST_KEY_POLICY=AutoAddPolicy
```

### 配置类

```python
class SSHConfig:
    @classmethod
    def load_configs(cls) -> Dict[str, Dict[str, str]]:
        cls._ssh_configs = {
            '192.168.10.152': {
                'username': get_env('SSH_USER_192_168_10_152', 'root'),
                'password': get_env('SSH_PASSWORD_192_168_10_152', ''),
            },
            # ... 更多主机配置
        }

        ssh_key_path = get_env('SSH_KEY_PATH')
        if ssh_key_path:
            for ip in cls._ssh_configs:
                cls._ssh_configs[ip]['key_filename'] = ssh_key_path

        return cls._ssh_configs
```

## 企业微信配置

### 基础配置

```env
# 企业微信配置
WECHAT_CORP_ID=your_corp_id
WECHAT_CORP_SECRET=your_corp_secret
WECHAT_AGENT_ID=your_agent_id
WECHAT_TOKEN=your_token
WECHAT_ENCODING_AES_KEY=your_encoding_aes_key
```

### API配置

```env
# API基础URL
WECHAT_API_BASE_URL=https://qyapi.weixin.qq.com/cgi-bin

# Token缓存时间 (秒)
WECHAT_TOKEN_CACHE_TTL=7200
```

### 消息配置

```env
# 消息重试配置
WECHAT_MESSAGE_RETRY_COUNT=3
WECHAT_MESSAGE_RETRY_DELAY=1
```

### 通知用户

```env
# 通知用户列表 (逗号分隔)
WECHAT_NOTIFY_USERS=llm-aitachi,user2,user3
```

### 配置类

```python
class WeChatConfig:
    CORP_ID = get_env('WECHAT_CORP_ID', '')
    CORP_SECRET = get_env('WECHAT_CORP_SECRET', '')
    AGENT_ID = get_env('WECHAT_AGENT_ID', '')
    TOKEN = get_env('WECHAT_TOKEN', '')
    ENCODING_AES_KEY = get_env('WECHAT_ENCODING_AES_KEY', '')
    API_BASE_URL = get_env('WECHAT_API_BASE_URL', 'https://qyapi.weixin.qq.com/cgi-bin')
    TOKEN_CACHE_TTL = get_env_int('WECHAT_TOKEN_CACHE_TTL', 7200)
    MESSAGE_RETRY_COUNT = get_env_int('WECHAT_MESSAGE_RETRY_COUNT', 3)
    MESSAGE_RETRY_DELAY = get_env_int('WECHAT_MESSAGE_RETRY_DELAY', 1)
    NOTIFY_USERS = get_env_list('WECHAT_NOTIFY_USERS', ['llm-aitachi'])
```

### 配置验证

```python
@classmethod
def validate(cls) -> bool:
    """验证企业微信配置是否完整"""
    return bool(cls.CORP_ID and cls.CORP_SECRET and cls.AGENT_ID)
```

## AI服务配置

### 分析引擎配置

```env
# AI分析服务
ANALYSIS_BASE_URL=http://192.168.101.214:6007
ANALYSIS_CHAT_ENDPOINT=/v1/chat/completions
ANALYSIS_MODEL_NAME=DeepAnalysis-32B
```

### 超时和重试

```env
# AI服务超时 (秒)
ANALYSIS_TIMEOUT=30

# 最大重试次数
ANALYSIS_MAX_RETRIES=3
```

### 配置类

```python
class AnalysisConfig:
    BASE_URL = get_env('ANALYSIS_BASE_URL', 'http://192.168.101.214:6007')
    CHAT_ENDPOINT = get_env('ANALYSIS_CHAT_ENDPOINT', '/v1/chat/completions')
    MODEL_NAME = get_env('ANALYSIS_MODEL_NAME', 'DeepAnalysis-32B')
    TIMEOUT = get_env_int('ANALYSIS_TIMEOUT', 30)
    MAX_RETRIES = get_env_int('ANALYSIS_MAX_RETRIES', 3)
```

## 日志配置

### 基础配置

```env
# 日志级别 (DEBUG/INFO/WARNING/ERROR)
LOG_LEVEL=INFO

# 日志格式
LOG_FORMAT=%(asctime)s - %(name)s - %(levelname)s - %(message)s

# 日期格式
LOG_DATE_FORMAT=%Y-%m-%d %H:%M:%S
```

### 文件配置

```env
# 日志文件大小限制 (字节)
LOG_MAX_BYTES=10485760

# 保留的日志文件数量
LOG_BACKUP_COUNT=5
```

### 配置类

```python
class LogConfig:
    LEVEL = get_env('LOG_LEVEL', 'INFO')
    FORMAT = get_env('LOG_FORMAT', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    DATE_FORMAT = get_env('LOG_DATE_FORMAT', '%Y-%m-%d %H:%M:%S')
    MAX_BYTES = get_env_int('LOG_MAX_BYTES', 10 * 1024 * 1024)
    BACKUP_COUNT = get_env_int('LOG_BACKUP_COUNT', 5)
```

## 巡检配置

### 阈值配置

```env
# 内存警告阈值 (百分比)
MEMORY_WARNING_THRESHOLD=80

# 内存严重阈值 (百分比)
MEMORY_CRITICAL_THRESHOLD=90

# 磁盘警告阈值 (百分比)
DISK_WARNING_THRESHOLD=80

# 磁盘严重阈值 (百分比)
DISK_CRITICAL_THRESHOLD=90
```

### 查询配置

```env
# 查询时间范围 (小时)
QUERY_HOURS=6
```

### 输出文件配置

输出文件路径在代码中配置：

```python
class InspectionConfig:
    MEMORY_WARNING_THRESHOLD = get_env_int('MEMORY_WARNING_THRESHOLD', 80)
    MEMORY_CRITICAL_THRESHOLD = get_env_int('MEMORY_CRITICAL_THRESHOLD', 90)
    DISK_WARNING_THRESHOLD = get_env_int('DISK_WARNING_THRESHOLD', 80)
    DISK_CRITICAL_THRESHOLD = get_env_int('DISK_CRITICAL_THRESHOLD', 90)
    QUERY_HOURS = get_env_int('QUERY_HOURS', 6)

    # 输出文件
    SYSTEM_INSPECTION_OUTPUT = SERVICES_DATA_DIR / 'system.json'
    MEMORY_INSPECTION_OUTPUT = SERVICES_DATA_DIR / 'memory_inspection.json'
    DISK_INSPECTION_OUTPUT = SERVICES_DATA_DIR / 'disk_inspection.json'
    HARDWARE_SUMMARY_OUTPUT = SERVICES_DATA_DIR / 'hardware_summary.txt'
    FULL_INSPECTION_OUTPUT = SERVICES_DATA_DIR / 'full_inspection.json'
```

## 服务器配置

### 端口配置

```env
# Web服务器
WEB_HOST=0.0.0.0
WEB_PORT=8080

# MCP服务器
MCP_HOST=0.0.0.0
MCP_PORT=8003

# 主服务
MAIN_HOST=0.0.0.0
MAIN_PORT=8004

# WebSocket
WS_HOST=0.0.0.0
WS_PORT=6007
```

### 配置类

```python
class ServerConfig:
    WEB_HOST = get_env('WEB_HOST', '0.0.0.0')
    WEB_PORT = get_env_int('WEB_PORT', 8080)
    MCP_HOST = get_env('MCP_HOST', '0.0.0.0')
    MCP_PORT = get_env_int('MCP_PORT', 8003)
    MAIN_HOST = get_env('MAIN_HOST', '0.0.0.0')
    MAIN_PORT = get_env_int('MAIN_PORT', 8004)
    WS_HOST = get_env('WS_HOST', '0.0.0.0')
    WS_PORT = get_env_int('WS_PORT', 6007)
```

## 安全配置

### CORS配置

```env
# 允许的跨域来源 (逗号分隔，* 表示允许所有)
ALLOWED_HOSTS=*
```

### 会话配置

```env
# 会话密钥 (必须修改)
SECRET_KEY=change-this-in-production
```

### 配置类

```python
class SecurityConfig:
    DEBUG = get_env_bool('DEBUG', False)
    ALLOWED_HOSTS = get_env_list('ALLOWED_HOSTS', ['*'])
    API_KEY = get_env('API_KEY', '')
    SECRET_KEY = get_env('SECRET_KEY', 'change-this-in-production')
```

## 配置验证

### 验证函数

```python
def validate_config() -> Dict[str, Any]:
    """
    验证配置完整性
    :return: 验证结果字典
    """
    results = {
        'valid': True,
        'warnings': [],
        'errors': []
    }

    # 检查数据库配置
    if not DatabaseConfig.PASSWORD:
        results['warnings'].append('数据库密码未设置')

    # 检查企业微信配置
    if not WeChatConfig.validate():
        results['errors'].append('企业微信配置不完整')
        results['valid'] = False

    # 检查SSH配置
    ssh_configs = SSHConfig.load_configs()
    for ip, config in ssh_configs.items():
        if not config.get('password') and not config.get('key_filename'):
            results['warnings'].append(f'SSH配置 {ip} 未设置密码或密钥文件')

    # 生产环境检查
    if not SecurityConfig.DEBUG:
        if DatabaseConfig.PASSWORD in ['123456', 'password', '']:
            results['errors'].append('生产环境不能使用默认密码')
            results['valid'] = False

    return results
```

### 运行验证

```bash
python -c "from config.settings import validate_config; import json; print(json.dumps(validate_config(), indent=2, ensure_ascii=False))"
```

## 配置最佳实践

### 1. 环境分离

- 开发环境: `.env.development`
- 测试环境: `.env.testing`
- 生产环境: `.env.production`

### 2. 敏感信息处理

- 不要将 `.env` 文件提交到版本控制
- 使用 `.env.example` 作为模板
- 定期轮换密钥和密码

### 3. 配置文档

- 记录所有配置项的含义
- 标注必需配置和可选配置
- 提供配置示例

---

**配置版本**: 1.0
**最后更新**: 2024-03-24
