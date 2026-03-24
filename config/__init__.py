# Author: Aitachi
# Contact: 44158892@qq.com
"""
配置模块
提供统一的配置管理
"""

# 导入新的配置中心
from config.settings import (
    # 环境变量获取函数
    get_env,
    get_env_int,
    get_env_bool,
    get_env_list,

    # 配置类
    DatabaseConfig,
    SSHConfig,
    WeChatConfig,
    AnalysisConfig,
    ServerConfig,
    LogConfig,
    InspectionConfig,
    SecurityConfig,

    # 向后兼容的配置字典
    DATABASE_CONFIG,
    SSH_CONFIGS,
    ANALYSIS_CONFIG,
    OUTPUT_FILES,

    # 工具函数
    validate_config,
    PROJECT_ROOT,
)

__all__ = [
    # 环境变量
    'get_env',
    'get_env_int',
    'get_env_bool',
    'get_env_list',

    # 配置类
    'DatabaseConfig',
    'SSHConfig',
    'WeChatConfig',
    'AnalysisConfig',
    'ServerConfig',
    'LogConfig',
    'InspectionConfig',
    'SecurityConfig',

    # 向后兼容
    'DATABASE_CONFIG',
    'SSH_CONFIGS',
    'ANALYSIS_CONFIG',
    'OUTPUT_FILES',

    # 工具
    'validate_config',
    'PROJECT_ROOT',
]
