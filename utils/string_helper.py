#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字符串处理工具
提供统一的编码处理和安全字符串转换功能
"""
import re
from typing import Any, Optional, Union


def safe_string(value: Any, default: str = '', encoding: str = 'utf-8') -> str:
    """
    安全地将值转换为字符串
    :param value: 要转换的值
    :param default: 转换失败时的默认值
    :param encoding: 字符编码
    :return: 转换后的字符串
    """
    if value is None:
        return default

    if isinstance(value, str):
        return value

    if isinstance(value, bytes):
        try:
            return value.decode(encoding)
        except (UnicodeDecodeError, AttributeError):
            return value.decode(encoding, errors='ignore')

    try:
        return str(value)
    except Exception:
        return default


def safe_bytes(value: Any, encoding: str = 'utf-8') -> bytes:
    """
    安全地将值转换为字节
    :param value: 要转换的值
    :param encoding: 字符编码
    :return: 转换后的字节
    """
    if value is None:
        return b''

    if isinstance(value, bytes):
        return value

    if isinstance(value, str):
        return value.encode(encoding)

    try:
        return str(value).encode(encoding)
    except Exception:
        return b''


def truncate_string(text: str, max_length: int, suffix: str = '...') -> str:
    """
    截断字符串到指定长度
    :param text: 原始字符串
    :param max_length: 最大长度
    :param suffix: 截断后添加的后缀
    :return: 截断后的字符串
    """
    if not text or len(text) <= max_length:
        return text

    if len(suffix) >= max_length:
        return text[:max_length]

    return text[:max_length - len(suffix)] + suffix


def sanitize_filename(filename: str, replacement: str = '_') -> str:
    """
    清理文件名，移除非法字符
    :param filename: 原始文件名
    :param replacement: 替换字符
    :return: 清理后的文件名
    """
    # 移除或替换非法字符
    illegal_chars = r'[<>:"/\\|?*\x00-\x1f]'
    sanitized = re.sub(illegal_chars, replacement, filename)

    # 移除多余的空格和点
    sanitized = sanitized.strip('. ')

    # 限制长度
    if len(sanitized) > 255:
        name, ext = sanitized.rsplit('.', 1) if '.' in sanitized else (sanitized, '')
        sanitized = name[:255 - len(ext)] + ('.' + ext if ext else '')

    return sanitized or 'unnamed'


def mask_sensitive_info(text: str, patterns: list = None) -> str:
    """
    脱敏处理敏感信息
    :param text: 原始文本
    :param patterns: 敏感信息模式列表
    :return: 脱敏后的文本
    """
    if not text:
        return text

    # 默认敏感信息模式
    default_patterns = [
        (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '***@***.***'),  # 邮箱
        (r'\b\d{11}\b', '***********'),  # 手机号
        (r'(password|passwd|pwd)[\'"\s:=]+[^\s\'"]+', '***'),  # 密码
        (r'(token|key|secret)[\'"\s:=]+[^\s\'"]+', '***'),  # 密钥
    ]

    patterns_to_use = patterns or default_patterns

    result = text
    for pattern, replacement in patterns_to_use:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)

    return result


def normalize_whitespace(text: str) -> str:
    """
    标准化空白字符
    :param text: 原始文本
    :return: 标准化后的文本
    """
    if not text:
        return text

    # 将多个空白字符替换为单个空格
    return ' '.join(text.split())


def escape_sql_like(text: str, escape_char: str = '\\') -> str:
    """
    转义SQL LIKE查询中的特殊字符
    :param text: 原始文本
    :param escape_char: 转义字符
    :return: 转义后的文本
    """
    if not text:
        return text

    special_chars = ['%', '_', escape_char]
    result = text

    for char in special_chars:
        result = result.replace(char, escape_char + char)

    return result


def format_size(size_bytes: int, precision: int = 2) -> str:
    """
    格式化字节大小为可读字符串
    :param size_bytes: 字节数
    :param precision: 小数位数
    :return: 格式化后的字符串
    """
    if size_bytes == 0:
        return '0 B'

    units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
    unit_index = 0
    size = float(size_bytes)

    while size >= 1024 and unit_index < len(units) - 1:
        size /= 1024
        unit_index += 1

    return f'{size:.{precision}f} {units[unit_index]}'


def format_duration(seconds: float) -> str:
    """
    格式化时间长度为可读字符串
    :param seconds: 秒数
    :return: 格式化后的字符串
    """
    if seconds < 0:
        return '0s'

    intervals = [
        ('d', 86400),
        ('h', 3600),
        ('m', 60),
        ('s', 1),
    ]

    result = []
    remaining = seconds

    for unit, unit_seconds in intervals:
        if remaining >= unit_seconds:
            value = int(remaining // unit_seconds)
            remaining %= unit_seconds
            result.append(f'{value}{unit}')

    return ' '.join(result) if result else '0s'


def extract_numbers(text: str) -> list:
    """
    从文本中提取所有数字
    :param text: 原始文本
    :return: 数字列表
    """
    return [int(match) for match in re.findall(r'\d+', text)]


def is_json(text: str) -> bool:
    """
    检查文本是否为有效的JSON
    :param text: 要检查的文本
    :return: 是否为有效JSON
    """
    if not text or not isinstance(text, str):
        return False

    text = text.strip()

    if not (text.startswith('{') or text.startswith('[')):
        return False

    try:
        import json
        json.loads(text)
        return True
    except (json.JSONDecodeError, ValueError):
        return False


def clean_html(text: str) -> str:
    """
    移除HTML标签，保留纯文本
    :param text: 包含HTML的文本
    :return: 清理后的文本
    """
    if not text:
        return text

    # 移除HTML标签
    clean = re.sub(r'<[^>]+>', '', text)
    # 解码HTML实体
    clean = clean.replace('&nbsp;', ' ').replace('&lt;', '<').replace('&gt;', '>')
    clean = clean.replace('&amp;', '&').replace('&quot;', '"').replace('&#39;', "'")

    return normalize_whitespace(clean)


if __name__ == '__main__':
    # 测试代码
    print("测试字符串工具:")

    # 测试 safe_string
    print(f"safe_string(b'hello'): {safe_string(b'hello')}")
    print(f"safe_string(None): {safe_string(None)}")

    # 测试 truncate_string
    print(f"truncate_string('hello world', 5): {truncate_string('hello world', 5)}")

    # 测试 sanitize_filename
    print(f"sanitize_filename('file/name<>.txt'): {sanitize_filename('file/name<>.txt')}")

    # 测试 mask_sensitive_info
    sensitive = "Contact: user@example.com, password: secret123"
    print(f"mask_sensitive_info: {mask_sensitive_info(sensitive)}")

    # 测试 format_size
    print(f"format_size(1024): {format_size(1024)}")
    print(f"format_size(1048576): {format_size(1048576)}")

    # 测试 format_duration
    print(f"format_duration(3661): {format_duration(3661)}")
