#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一异常定义
提供应用中使用的所有自定义异常类
"""


class BaseEnvomException(Exception):
    """基础异常类"""

    def __init__(self, message: str, details: dict = None):
        self.message = message
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            'error_type': self.__class__.__name__,
            'message': self.message,
            'details': self.details
        }


# ==================== 配置异常 ====================
class ConfigurationError(BaseEnvomException):
    """配置错误异常"""
    pass


class MissingEnvironmentVariable(ConfigurationError):
    """缺少必需的环境变量"""

    def __init__(self, variable_name: str):
        super().__init__(f"缺少必需的环境变量: {variable_name}")
        self.variable_name = variable_name


class InvalidConfiguration(ConfigurationError):
    """无效的配置值"""

    def __init__(self, config_key: str, config_value: any, reason: str = ""):
        message = f"无效的配置值: {config_key} = {config_value}"
        if reason:
            message += f" ({reason})"
        super().__init__(message)
        self.config_key = config_key
        self.config_value = config_value


# ==================== 数据库异常 ====================
class DatabaseError(BaseEnvomException):
    """数据库错误基类"""
    pass


class DatabaseConnectionError(DatabaseError):
    """数据库连接错误"""

    def __init__(self, host: str, port: int, details: str = ""):
        message = f"无法连接到数据库: {host}:{port}"
        if details:
            message += f" - {details}"
        super().__init__(message)
        self.host = host
        self.port = port


class DatabaseQueryError(DatabaseError):
    """数据库查询错误"""

    def __init__(self, query: str, params: tuple = None, details: str = ""):
        message = f"数据库查询执行失败"
        if details:
            message += f": {details}"
        super().__init__(message)
        self.query = query
        self.params = params


class DatabaseTransactionError(DatabaseError):
    """数据库事务错误"""
    pass


class ConnectionPoolExhausted(DatabaseError):
    """连接池已耗尽"""

    def __init__(self, pool_size: int):
        super().__init__(f"数据库连接池已耗尽，当前池大小: {pool_size}")
        self.pool_size = pool_size


# ==================== SSH异常 ====================
class SSHError(BaseEnvomException):
    """SSH错误基类"""
    pass


class SSHConnectionError(SSHError):
    """SSH连接错误"""

    def __init__(self, host: str, username: str, details: str = ""):
        message = f"SSH连接失败: {username}@{host}"
        if details:
            message += f" - {details}"
        super().__init__(message)
        self.host = host
        self.username = username


class SSHAuthenticationError(SSHConnectionError):
    """SSH认证失败"""

    def __init__(self, host: str, username: str):
        super().__init__(host, username, "认证失败，请检查用户名和密码/密钥")


class SSHCommandError(SSHError):
    """SSH命令执行错误"""

    def __init__(self, host: str, command: str, exit_code: int = None, output: str = ""):
        message = f"SSH命令执行失败: {command}"
        if exit_code is not None:
            message += f" (退出码: {exit_code})"
        super().__init__(message)
        self.host = host
        self.command = command
        self.exit_code = exit_code
        self.output = output


class SSHConfigNotFoundError(SSHError):
    """SSH配置未找到"""

    def __init__(self, host: str):
        super().__init__(f"未找到主机的SSH配置: {host}")
        self.host = host


class SSHTimeoutError(SSHError):
    """SSH操作超时"""

    def __init__(self, host: str, operation: str, timeout: int):
        super().__init__(f"SSH操作超时: {operation} 在 {host} (超时时间: {timeout}秒)")
        self.host = host
        self.operation = operation
        self.timeout = timeout


# ==================== 企业微信异常 ====================
class WeChatError(BaseEnvomException):
    """企业微信错误基类"""
    pass


class WeChatAuthenticationError(WeChatError):
    """企业微信认证失败"""

    def __init__(self, details: str = ""):
        message = "企业微信认证失败"
        if details:
            message += f": {details}"
        super().__init__(message)


class WeChatTokenError(WeChatError):
    """获取企业微信Token失败"""

    def __init__(self, error_code: int = None, error_msg: str = ""):
        message = "获取企业微信Access Token失败"
        if error_code:
            message += f" (错误码: {error_code})"
        if error_msg:
            message += f": {error_msg}"
        super().__init__(message)
        self.error_code = error_code
        self.error_msg = error_msg


class WeChatMessageError(WeChatError):
    """发送企业微信消息失败"""

    def __init__(self, to_user: str, error_code: int = None, error_msg: str = ""):
        message = f"发送企业微信消息失败: 收件人 {to_user}"
        if error_code:
            message += f" (错误码: {error_code})"
        if error_msg:
            message += f": {error_msg}"
        super().__init__(message)
        self.to_user = to_user
        self.error_code = error_code
        self.error_msg = error_msg


class WeChatSignatureError(WeChatError):
    """企业微信签名验证失败"""

    def __init__(self, details: str = ""):
        message = "企业微信签名验证失败"
        if details:
            message += f": {details}"
        super().__init__(message)


class WeChatConfigurationError(WeChatError):
    """企业微信配置错误"""

    def __init__(self, missing_config: str):
        super().__init__(f"企业微信配置缺失: {missing_config}")
        self.missing_config = missing_config


# ==================== 巡检异常 ====================
class InspectionError(BaseEnvomException):
    """巡检错误基类"""
    pass


class InspectionConfigError(InspectionError):
    """巡检配置错误"""
    pass


class InspectionDataError(InspectionError):
    """巡检数据处理错误"""

    def __init__(self, data_type: str, details: str = ""):
        message = f"巡检数据处理错误: {data_type}"
        if details:
            message += f" - {details}"
        super().__init__(message)


class InspectionThresholdError(InspectionError):
    """巡检阈值错误"""

    def __init__(self, metric: str, value: float, threshold: float):
        super().__init__(f"{metric} 值 {value} 超过阈值 {threshold}")
        self.metric = metric
        self.value = value
        self.threshold = threshold


# ==================== API异常 ====================
class APIError(BaseEnvomException):
    """API错误基类"""
    pass


class APIRequestError(APIError):
    """API请求错误"""

    def __init__(self, url: str, status_code: int = None, details: str = ""):
        message = f"API请求失败: {url}"
        if status_code:
            message += f" (状态码: {status_code})"
        if details:
            message += f" - {details}"
        super().__init__(message)
        self.url = url
        self.status_code = status_code


class APITimeoutError(APIError):
    """API超时"""

    def __init__(self, url: str, timeout: int):
        super().__init__(f"API请求超时: {url} (超时时间: {timeout}秒)")
        self.url = url
        self.timeout = timeout


class APIResponseError(APIError):
    """API响应错误"""

    def __init__(self, url: str, details: str = ""):
        message = f"API响应格式错误: {url}"
        if details:
            message += f" - {details}"
        super().__init__(message)
        self.url = url


# ==================== 文件操作异常 ====================
class FileOperationError(BaseEnvomException):
    """文件操作错误基类"""
    pass


class FileReadError(FileOperationError):
    """文件读取错误"""

    def __init__(self, file_path: str, details: str = ""):
        message = f"文件读取失败: {file_path}"
        if details:
            message += f" - {details}"
        super().__init__(message)
        self.file_path = file_path


class FileWriteError(FileOperationError):
    """文件写入错误"""

    def __init__(self, file_path: str, details: str = ""):
        message = f"文件写入失败: {file_path}"
        if details:
            message += f" - {details}"
        super().__init__(message)
        self.file_path = file_path


class FileParseError(FileOperationError):
    """文件解析错误"""

    def __init__(self, file_path: str, file_type: str, details: str = ""):
        message = f"文件解析失败: {file_path} (类型: {file_type})"
        if details:
            message += f" - {details}"
        super().__init__(message)
        self.file_path = file_path
        self.file_type = file_type


# ==================== 服务异常 ====================
class ServiceError(BaseEnvomException):
    """服务错误基类"""
    pass


class ServiceNotFoundError(ServiceError):
    """服务未找到"""

    def __init__(self, service_name: str):
        super().__init__(f"服务未找到: {service_name}")
        self.service_name = service_name


class ServiceExecutionError(ServiceError):
    """服务执行错误"""

    def __init__(self, service_name: str, details: str = ""):
        message = f"服务执行失败: {service_name}"
        if details:
            message += f" - {details}"
        super().__init__(message)
        self.service_name = service_name


class ServiceTimeoutError(ServiceError):
    """服务执行超时"""

    def __init__(self, service_name: str, timeout: int):
        super().__init__(f"服务执行超时: {service_name} (超时时间: {timeout}秒)")
        self.service_name = service_name
        self.timeout = timeout


# ==================== 验证异常 ====================
class ValidationError(BaseEnvomException):
    """验证错误基类"""
    pass


class InvalidParameterError(ValidationError):
    """无效的参数"""

    def __init__(self, param_name: str, param_value: any, reason: str = ""):
        message = f"无效的参数: {param_name} = {param_value}"
        if reason:
            message += f" ({reason})"
        super().__init__(message)
        self.param_name = param_name
        self.param_value = param_value


class MissingParameterError(ValidationError):
    """缺少必需参数"""

    def __init__(self, param_name: str):
        super().__init__(f"缺少必需参数: {param_name}")
        self.param_name = param_name


# ==================== 辅助函数 ====================
def format_exception(exception: Exception) -> dict:
    """
    将异常格式化为字典
    :param exception: 异常对象
    :return: 格式化的字典
    """
    if isinstance(exception, BaseEnvomException):
        return exception.to_dict()

    return {
        'error_type': exception.__class__.__name__,
        'message': str(exception),
        'details': {}
    }


def create_error_response(exception: Exception, include_traceback: bool = False) -> dict:
    """
    创建标准错误响应
    :param exception: 异常对象
    :param include_traceback: 是否包含堆栈跟踪
    :return: 错误响应字典
    """
    import sys
    from datetime import datetime

    response = {
        'success': False,
        'error': format_exception(exception),
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

    if include_traceback:
        response['traceback'] = sys.exc_info()[2]

    return response
