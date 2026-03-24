#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一配置管理中心
支持环境变量、配置文件和默认值
"""
import os
from pathlib import Path
from typing import Optional, Dict, Any
import sys

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / 'data'
LOGS_DIR = PROJECT_ROOT / 'logs'
SERVICES_DATA_DIR = PROJECT_ROOT / 'services' / 'data'

# 确保必要的目录存在
for directory in [DATA_DIR, LOGS_DIR, SERVICES_DATA_DIR]:
    directory.mkdir(exist_ok=True)


class ConfigurationError(Exception):
    """配置错误异常"""
    pass


def _load_env_file(env_file: Path = None) -> None:
    """
    手动加载 .env 文件（不依赖 python-dotenv）
    """
    if env_file is None:
        env_file = PROJECT_ROOT / '.env'

    if not env_file.exists():
        return

    try:
        with open(env_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # 跳过注释和空行
                if not line or line.startswith('#'):
                    continue
                # 解析键值对
                if '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    # 移除引号
                    if value.startswith('"') and value.endswith('"'):
                        value = value[1:-1]
                    elif value.startswith("'") and value.endswith("'"):
                        value = value[1:-1]
                    # 只有当环境变量不存在时才设置
                    if key not in os.environ:
                        os.environ[key] = value
    except Exception as e:
        print(f"警告: 加载 .env 文件失败: {e}")


# 在模块加载时尝试加载 .env 文件
_load_env_file()


def get_env(key: str, default: Any = None, required: bool = False) -> Optional[str]:
    """
    获取环境变量
    :param key: 环境变量名
    :param default: 默认值
    :param required: 是否必需，如果为True且值不存在则抛出异常
    :return: 环境变量值
    """
    value = os.environ.get(key, default)
    if required and value is None:
        raise ConfigurationError(f"缺少必需的环境变量: {key}")
    return value


def get_env_int(key: str, default: int = 0, required: bool = False) -> int:
    """获取整数类型的环境变量"""
    value = get_env(key, default, required)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        raise ConfigurationError(f"环境变量 {key} 的值必须是整数: {value}")


def get_env_bool(key: str, default: bool = False, required: bool = False) -> bool:
    """获取布尔类型的环境变量"""
    value = get_env(key, default, required)
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).lower() in ('true', '1', 'yes', 'on')


def get_env_list(key: str, default: list = None, separator: str = ',', required: bool = False) -> list:
    """获取列表类型的环境变量"""
    value = get_env(key, None, required)
    if value is None:
        return default if default is not None else []
    return [item.strip() for item in value.split(separator) if item.strip()]


# ==================== 数据库配置 ====================
class DatabaseConfig:
    """数据库配置"""

    HOST = get_env('DB_HOST', '192.168.101.62')
    PORT = get_env_int('DB_PORT', 3306)
    USER = get_env('DB_USER', 'root')
    PASSWORD = get_env('DB_PASSWORD', required=False)  # 生产环境必须设置
    DATABASE = get_env('DB_NAME', 'envom')
    CHARSET = get_env('DB_CHARSET', 'utf8mb4')
    SSL_ENABLED = get_env_bool('DB_SSL_ENABLED', False)
    CONNECT_TIMEOUT = get_env_int('DB_CONNECT_TIMEOUT', 10)
    READ_TIMEOUT = get_env_int('DB_READ_TIMEOUT', 10)
    WRITE_TIMEOUT = get_env_int('DB_WRITE_TIMEOUT', 10)
    POOL_SIZE = get_env_int('DB_POOL_SIZE', 5)
    MAX_OVERFLOW = get_env_int('DB_MAX_OVERFLOW', 10)
    POOL_RECYCLE = get_env_int('DB_POOL_RECYCLE', 3600)

    @classmethod
    def to_dict(cls) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'host': cls.HOST,
            'port': cls.PORT,
            'user': cls.USER,
            'password': cls.PASSWORD,
            'database': cls.DATABASE,
            'charset': cls.CHARSET,
            'ssl': {} if not cls.SSL_ENABLED else {'ssl': True},
            'connect_timeout': cls.CONNECT_TIMEOUT,
            'read_timeout': cls.READ_TIMEOUT,
            'write_timeout': cls.WRITE_TIMEOUT,
        }

    @classmethod
    def get_connection_string(cls) -> str:
        """获取连接字符串"""
        return (
            f"mysql+pymysql://{cls.USER}:{cls.PASSWORD}@"
            f"{cls.HOST}:{cls.PORT}/{cls.DATABASE}"
            f"?charset={cls.CHARSET}"
        )


# ==================== SSH配置 ====================
class SSHConfig:
    """SSH连接配置"""

    # 从环境变量加载SSH配置，格式: SSH_CONFIG_192_168_10_152=user:password
    _ssh_configs: Dict[str, Dict[str, str]] = {}

    @classmethod
    def load_configs(cls) -> Dict[str, Dict[str, str]]:
        """从环境变量加载SSH配置"""
        if cls._ssh_configs:
            return cls._ssh_configs

        # 默认配置（仅用于开发）
        cls._ssh_configs = {
            '192.168.10.152': {
                'username': get_env('SSH_USER_192_168_10_152', 'root'),
                'password': get_env('SSH_PASSWORD_192_168_10_152', ''),
            },
            '192.168.101.222': {
                'username': get_env('SSH_USER_192_168_101_222', 'root'),
                'password': get_env('SSH_PASSWORD_192_168_101_222', ''),
            },
            '192.168.121.23': {
                'username': get_env('SSH_USER_192_168_121_23', 'root'),
                'password': get_env('SSH_PASSWORD_192_168_121_23', ''),
            },
            '192.168.121.26': {
                'username': get_env('SSH_USER_192_168_121_26', 'root'),
                'password': get_env('SSH_PASSWORD_192_168_121_26', ''),
            },
        }

        # 检查是否配置了SSH密钥
        ssh_key_path = get_env('SSH_KEY_PATH')
        if ssh_key_path:
            for ip in cls._ssh_configs:
                cls._ssh_configs[ip]['key_filename'] = ssh_key_path

        return cls._ssh_configs

    @classmethod
    def get_config(cls, ip: str) -> Optional[Dict[str, str]]:
        """获取指定IP的SSH配置"""
        configs = cls.load_configs()
        return configs.get(ip)

    @classmethod
    def get_all_ips(cls) -> list:
        """获取所有配置的IP列表"""
        return list(cls.load_configs().keys())

    CONNECT_TIMEOUT = get_env_int('SSH_CONNECT_TIMEOUT', 15)
    COMMAND_TIMEOUT = get_env_int('SSH_COMMAND_TIMEOUT', 30)
    HOST_KEY_POLICY = get_env('SSH_HOST_KEY_POLICY', 'AutoAddPolicy')  # AutoAddPolicy 或 RejectPolicy


# ==================== 企业微信配置 ====================
class WeChatConfig:
    """企业微信配置"""

    CORP_ID = get_env('WECHAT_CORP_ID', '')
    CORP_SECRET = get_env('WECHAT_CORP_SECRET', '')
    AGENT_ID = get_env('WECHAT_AGENT_ID', '')
    TOKEN = get_env('WECHAT_TOKEN', '')
    ENCODING_AES_KEY = get_env('WECHAT_ENCODING_AES_KEY', '')

    # API配置
    API_BASE_URL = get_env('WECHAT_API_BASE_URL', 'https://qyapi.weixin.qq.com/cgi-bin')
    TOKEN_CACHE_TTL = get_env_int('WECHAT_TOKEN_CACHE_TTL', 7200)  # token缓存时间（秒）

    # 消息配置
    MESSAGE_RETRY_COUNT = get_env_int('WECHAT_MESSAGE_RETRY_COUNT', 3)
    MESSAGE_RETRY_DELAY = get_env_int('WECHAT_MESSAGE_RETRY_DELAY', 1)

    # 通知用户列表
    NOTIFY_USERS = get_env_list('WECHAT_NOTIFY_USERS', ['llm-aitachi'])

    @classmethod
    def validate(cls) -> bool:
        """验证企业微信配置是否完整"""
        return bool(cls.CORP_ID and cls.CORP_SECRET and cls.AGENT_ID)


# ==================== 分析引擎配置 ====================
class AnalysisConfig:
    """AI分析引擎配置"""

    BASE_URL = get_env('ANALYSIS_BASE_URL', 'http://192.168.101.214:6007')
    CHAT_ENDPOINT = get_env('ANALYSIS_CHAT_ENDPOINT', '/v1/chat/completions')
    MODEL_NAME = get_env('ANALYSIS_MODEL_NAME', 'DeepAnalysis-32B')
    TIMEOUT = get_env_int('ANALYSIS_TIMEOUT', 30)
    MAX_RETRIES = get_env_int('ANALYSIS_MAX_RETRIES', 3)


# ==================== 服务器配置 ====================
class ServerConfig:
    """服务器配置"""

    # Web服务器
    WEB_HOST = get_env('WEB_HOST', '0.0.0.0')
    WEB_PORT = get_env_int('WEB_PORT', 8080)

    # MCP服务器
    MCP_HOST = get_env('MCP_HOST', '0.0.0.0')
    MCP_PORT = get_env_int('MCP_PORT', 8003)

    # 主服务
    MAIN_HOST = get_env('MAIN_HOST', '0.0.0.0')
    MAIN_PORT = get_env_int('MAIN_PORT', 8004)

    # WebSocket
    WS_HOST = get_env('WS_HOST', '0.0.0.0')
    WS_PORT = get_env_int('WS_PORT', 6007)


# ==================== 日志配置 ====================
class LogConfig:
    """日志配置"""

    LEVEL = get_env('LOG_LEVEL', 'INFO')
    FORMAT = get_env('LOG_FORMAT', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    DATE_FORMAT = get_env('LOG_DATE_FORMAT', '%Y-%m-%d %H:%M:%S')
    MAX_BYTES = get_env_int('LOG_MAX_BYTES', 10 * 1024 * 1024)  # 10MB
    BACKUP_COUNT = get_env_int('LOG_BACKUP_COUNT', 5)

    # 日志文件路径
    MAIN_LOG = LOGS_DIR / 'app.log'
    ERROR_LOG = LOGS_DIR / 'error.log'
    ACCESS_LOG = LOGS_DIR / 'access.log'
    CHAT_LOG = LOGS_DIR / 'chat.log'


# ==================== 巡检配置 ====================
class InspectionConfig:
    """巡检配置"""

    # 阈值配置
    MEMORY_WARNING_THRESHOLD = get_env_int('MEMORY_WARNING_THRESHOLD', 80)
    MEMORY_CRITICAL_THRESHOLD = get_env_int('MEMORY_CRITICAL_THRESHOLD', 90)
    DISK_WARNING_THRESHOLD = get_env_int('DISK_WARNING_THRESHOLD', 80)
    DISK_CRITICAL_THRESHOLD = get_env_int('DISK_CRITICAL_THRESHOLD', 90)

    # 查询时间范围（小时）
    QUERY_HOURS = get_env_int('QUERY_HOURS', 6)

    # 输出文件路径
    SYSTEM_INSPECTION_OUTPUT = SERVICES_DATA_DIR / 'system.json'
    MEMORY_INSPECTION_OUTPUT = SERVICES_DATA_DIR / 'memory_inspection.json'
    DISK_INSPECTION_OUTPUT = SERVICES_DATA_DIR / 'disk_inspection.json'
    HARDWARE_SUMMARY_OUTPUT = SERVICES_DATA_DIR / 'hardware_summary.txt'
    FULL_INSPECTION_OUTPUT = SERVICES_DATA_DIR / 'full_inspection.json'


# ==================== 安全配置 ====================
class SecurityConfig:
    """安全配置"""

    # 启用开发模式（仅用于调试）
    DEBUG = get_env_bool('DEBUG', False)

    # 允许的主机（CORS）
    ALLOWED_HOSTS = get_env_list('ALLOWED_HOSTS', ['*'])

    # API密钥（如果需要）
    API_KEY = get_env('API_KEY', '')

    # 会话密钥
    SECRET_KEY = get_env('SECRET_KEY', 'change-this-in-production')


# ==================== 配置验证 ====================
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
        results['warnings'].append('数据库密码未设置，使用默认值（不推荐用于生产环境）')

    # 检查企业微信配置
    if not WeChatConfig.validate():
        results['errors'].append('企业微信配置不完整（CORP_ID, CORP_SECRET, AGENT_ID）')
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

        if WeChatConfig.TOKEN in ['111222', '']:
            results['errors'].append('生产环境必须设置有效的企业微信Token')
            results['valid'] = False

    return results


# ==================== 向后兼容 ====================
# 提供向后兼容的配置字典格式
DATABASE_CONFIG = DatabaseConfig.to_dict()

SSH_CONFIGS = SSHConfig.load_configs()

ANALYSIS_CONFIG = {
    'base_url': AnalysisConfig.BASE_URL,
    'chat_endpoint': AnalysisConfig.CHAT_ENDPOINT,
    'model_name': AnalysisConfig.MODEL_NAME,
}

OUTPUT_FILES = {
    'system_inspection': str(InspectionConfig.SYSTEM_INSPECTION_OUTPUT),
    'memory_inspection': str(InspectionConfig.MEMORY_INSPECTION_OUTPUT),
    'disk_inspection': str(InspectionConfig.DISK_INSPECTION_OUTPUT),
    'hardware_summary': str(InspectionConfig.HARDWARE_SUMMARY_OUTPUT),
}


if __name__ == '__main__':
    # 配置验证
    print("=" * 60)
    print("配置验证")
    print("=" * 60)

    validation = validate_config()

    print(f"\n配置状态: {'有效' if validation['valid'] else '无效'}")

    if validation['warnings']:
        print("\n警告:")
        for warning in validation['warnings']:
            print(f"  - {warning}")

    if validation['errors']:
        print("\n错误:")
        for error in validation['errors']:
            print(f"  - {error}")

    print("\n当前配置:")
    print(f"  项目根目录: {PROJECT_ROOT}")
    print(f"  数据目录: {DATA_DIR}")
    print(f"  日志目录: {LOGS_DIR}")
    print(f"\n  数据库: {DatabaseConfig.HOST}:{DatabaseConfig.PORT}/{DatabaseConfig.DATABASE}")
    print(f"  分析引擎: {AnalysisConfig.BASE_URL}")
    print(f"  Web服务器: {ServerConfig.WEB_HOST}:{ServerConfig.WEB_PORT}")
