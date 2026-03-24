#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Author: Aitachi
# Contact: 44158892@qq.com

"""
日志配置模块
提供统一的日志配置和脱敏功能
"""
import logging
import sys
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional
from datetime import datetime

from config.settings import LogConfig
from utils.path_helper import get_logs_dir


class SensitiveDataFilter(logging.Filter):
    """
    敏感信息过滤器
    自动脱敏日志中的敏感信息
    """

    # 敏感信息模式
    PATTERNS = [
        # 密码
        (r'password["\']?\s*[:=]\s*["\']?[^"\'>\s]+', 'password=***'),
        (r'passwd["\']?\s*[:=]\s*["\']?[^"\'>\s]+', 'passwd=***'),
        (r'pwd["\']?\s*[:=]\s*["\']?[^"\'>\s]+', 'pwd=***'),

        # Token
        (r'token["\']?\s*[:=]\s*["\']?[^"\'>\s]{20,}', 'token=***'),
        (r'access_token["\']?\s*[:=]\s*["\']?[^"\'>\s]{20,}', 'access_token=***'),

        # API密钥
        (r'api_key["\']?\s*[:=]\s*["\']?[^"\'>\s]{20,}', 'api_key=***'),
        (r'secret["\']?\s*[:=]\s*["\']?[^"\'>\s]{20,}', 'secret=***'),
        (r'key["\']?\s*[:=]\s*["\']?[^"\'>\s]{20,}', 'key=***'),

        # IP地址（可选，根据需要启用）
        # (r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', '***.***.***.***'),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        """过滤日志记录，脱敏敏感信息"""
        import re

        msg = record.getMessage()

        # 检查是否是敏感信息
        for pattern, replacement in self.PATTERNS:
            if re.search(pattern, msg, re.IGNORECASE):
                # 修改日志消息
                record.msg = re.sub(pattern, replacement, str(record.msg), flags=re.IGNORECASE)
                if record.args:
                    new_args = []
                    for arg in record.args:
                        if isinstance(arg, str):
                            new_args.append(re.sub(pattern, replacement, arg, flags=re.IGNORECASE))
                        else:
                            new_args.append(arg)
                    record.args = tuple(new_args)

        return True


def setup_logger(
    name: str,
    level: int = None,
    log_to_file: bool = True,
    log_to_console: bool = True,
    sensitive_filter: bool = True
) -> logging.Logger:
    """
    设置日志记录器
    :param name: 日志记录器名称
    :param level: 日志级别
    :param log_to_file: 是否记录到文件
    :param log_to_console: 是否输出到控制台
    :param sensitive_filter: 是否启用敏感信息过滤
    :return: 配置好的日志记录器
    """
    logger = logging.getLogger(name)

    # 避免重复配置
    if logger.handlers:
        return logger

    # 确定日志级别
    if level is None:
        level_str = LogConfig.LEVEL.upper()
        level = getattr(logging, level_str, logging.INFO)

    logger.setLevel(level)

    # 创建格式化器
    formatter = logging.Formatter(
        LogConfig.FORMAT,
        datefmt=LogConfig.DATE_FORMAT
    )

    # 添加敏感信息过滤器
    if sensitive_filter:
        sensitive_filter_obj = SensitiveDataFilter()
        logger.addFilter(sensitive_filter_obj)

    # 控制台处理器
    if log_to_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # 文件处理器
    if log_to_file:
        logs_dir = get_logs_dir()
        logs_dir.mkdir(parents=True, exist_ok=True)

        # 主日志文件
        main_log_file = logs_dir / 'app.log'
        file_handler = RotatingFileHandler(
            main_log_file,
            maxBytes=LogConfig.MAX_BYTES,
            backupCount=LogConfig.BACKUP_COUNT,
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # 错误日志文件
        error_log_file = logs_dir / 'error.log'
        error_handler = RotatingFileHandler(
            error_log_file,
            maxBytes=LogConfig.MAX_BYTES,
            backupCount=LogConfig.BACKUP_COUNT,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        logger.addHandler(error_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    获取日志记录器
    :param name: 日志记录器名称
    :return: 日志记录器实例
    """
    return logging.getLogger(name)


def log_exception(logger: logging.Logger, message: str, exc_info: bool = True) -> None:
    """
    记录异常信息
    :param logger: 日志记录器
    :param message: 消息
    :param exc_info: 是否包含异常信息
    """
    logger.error(message, exc_info=exc_info)


def log_function_call(logger: logging.Logger, func_name: str, **kwargs) -> None:
    """
    记录函数调用
    :param logger: 日志记录器
    :param func_name: 函数名
    :param kwargs: 函数参数
    """
    args_str = ', '.join(f'{k}={v}' for k, v in kwargs.items())
    logger.debug(f"调用函数: {func_name}({args_str})")


class LoggerContextManager:
    """
    日志上下文管理器
    用于临时修改日志级别
    """

    def __init__(self, logger: logging.Logger, level: int):
        """
        初始化
        :param logger: 日志记录器
        :param level: 临时日志级别
        """
        self.logger = logger
        self.new_level = level
        self.old_level = None

    def __enter__(self):
        """进入上下文"""
        self.old_level = self.logger.level
        self.logger.setLevel(self.new_level)
        return self.logger

    def __exit__(self, exc_type, exc_val, exc_tb):
        """退出上下文"""
        if self.old_level is not None:
            self.logger.setLevel(self.old_level)
        return False


def temporary_debug_level(logger: logging.Logger):
    """
    临时设置DEBUG级别的上下文管理器
    :param logger: 日志记录器
    :return: 上下文管理器
    """
    return LoggerContextManager(logger, logging.DEBUG)


if __name__ == '__main__':
    # 测试代码
    logger = setup_logger(__name__, level=logging.DEBUG)

    logger.debug("这是一条DEBUG消息")
    logger.info("这是一条INFO消息")
    logger.warning("这是一条WARNING消息")
    logger.error("这是一条ERROR消息")

    # 测试敏感信息过滤
    logger.info("连接数据库: host=localhost, password=secret123, user=admin")
    logger.info("API请求: token=abcdefghijklmnopqrstuvwxyz123456")

    print("\n日志文件位置:", get_logs_dir())
