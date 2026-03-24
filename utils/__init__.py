# Author: Aitachi
# Contact: 44158892@qq.com

"""
工具模块
提供各种实用工具类和函数
"""

# 日志工具
from utils.logger import setup_logger, get_logger

# 数据库工具
from utils.database import Database, get_connection, get_database_instance
from utils.database_pool import (
    get_pool,
    get_db_connection,
    get_db_manager,
    DatabaseManager
)

# 异常定义
from utils.exceptions import (
    BaseEnvomException,
    ConfigurationError,
    DatabaseError,
    SSHError,
    WeChatError,
    InspectionError,
    ValidationError,
)

# 路径工具
from utils.path_helper import (
    get_project_root,
    get_data_dir,
    get_logs_dir,
    resolve_path,
    ensure_dir,
)

# 字符串工具
from utils.string_helper import (
    safe_string,
    safe_bytes,
    truncate_string,
    sanitize_filename,
    mask_sensitive_info,
    format_size,
    format_duration,
)

# 服务器辅助工具
from utils.server_helpers import (
    GracefulShutdown,
    HealthChecker,
    get_health_checker,
    get_shutdown_manager,
    setup_server_signals,
    with_timeout,
    retry_on_exception,
)

# 异步HTTP客户端 (第三阶段新增)
from utils.http_client import (
    AsyncHTTPClient,
    LLMClient,
    get_llm_client,
    close_llm_client,
    llm_client_context,
    call_ai_analysis,
)

# 健康检查和优雅关闭 (第三阶段新增)
from utils.health import (
    HealthStatus,
    ComponentHealth,
    HealthChecker,
    get_health_checker,
    GracefulShutdown,
    get_shutdown_manager,
    setup_server_signals as setup_health_signals,
    TimeoutConfig,
    with_timeout as health_with_timeout,
    retry_on_exception as health_retry_exception,
    create_health_check_response,
    create_liveness_response,
    create_readiness_response,
    setup_default_health_checks,
)

# 异步SSH客户端池 (第三阶段新增)
from utils.async_ssh_client import (
    AsyncSSHClient,
    AsyncSSHPool,
    get_ssh_pool,
    close_ssh_pool,
    ssh_pool_context,
    execute_on_multiple_hosts,
    batch_execute_commands as batch_ssh_commands,
)

# 数据验证模型 (第三阶段新增)
from utils.schemas import (
    TimestampMixin,
    BaseSchema,
    PaginationParams,
    PaginationResponse,
    InspectionParams,
    FullInspectionParams,
    ServerInfo,
    SSHConnectionInfo,
    InspectionResult,
    MemoryUpgradeRecord,
    EnvironmentMonitorData,
    HardwareAnalysisResult,
    ServiceResponse,
    # 辅助函数
    validate_ip_address,
    validate_port,
    sanitize_input,
    normalize_none,
    safe_float,
    safe_int,
    safe_str,
    clean_dict,
)

__all__ = [
    # 日志
    'setup_logger',
    'get_logger',

    # 数据库
    'Database',
    'get_connection',
    'get_database_instance',
    'get_pool',
    'get_db_connection',
    'get_db_manager',
    'DatabaseManager',

    # 异常
    'BaseEnvomException',
    'ConfigurationError',
    'DatabaseError',
    'SSHError',
    'WeChatError',
    'InspectionError',
    'ValidationError',

    # 路径
    'get_project_root',
    'get_data_dir',
    'get_logs_dir',
    'resolve_path',
    'ensure_dir',

    # 字符串
    'safe_string',
    'safe_bytes',
    'truncate_string',
    'sanitize_filename',
    'mask_sensitive_info',
    'format_size',
    'format_duration',

    # 服务器
    'GracefulShutdown',
    'HealthChecker',
    'get_health_checker',
    'get_shutdown_manager',
    'setup_server_signals',
    'with_timeout',
    'retry_on_exception',

    # 异步HTTP客户端 (第三阶段新增)
    'AsyncHTTPClient',
    'LLMClient',
    'get_llm_client',
    'close_llm_client',
    'llm_client_context',
    'call_ai_analysis',

    # 健康检查 (第三阶段新增)
    'HealthStatus',
    'ComponentHealth',
    'get_health_checker',
    'setup_health_signals',
    'TimeoutConfig',
    'health_with_timeout',
    'health_retry_exception',
    'create_health_check_response',
    'create_liveness_response',
    'create_readiness_response',
    'setup_default_health_checks',

    # 数据验证 (第三阶段新增)
    'TimestampMixin',
    'BaseSchema',
    'PaginationParams',
    'PaginationResponse',
    'InspectionParams',
    'FullInspectionParams',
    'ServerInfo',
    'SSHConnectionInfo',
    'InspectionResult',
    'MemoryUpgradeRecord',
    'EnvironmentMonitorData',
    'HardwareAnalysisResult',
    'ServiceResponse',
    'validate_ip_address',
    'validate_port',
    'sanitize_input',
    'normalize_none',
    'safe_float',
    'safe_int',
    'safe_str',
    'clean_dict',

    # 异步SSH客户端池 (第三阶段新增)
    'AsyncSSHClient',
    'AsyncSSHPool',
    'get_ssh_pool',
    'close_ssh_pool',
    'ssh_pool_context',
    'execute_on_multiple_hosts',
    'batch_ssh_commands',
]
