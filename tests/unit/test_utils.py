#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
工具模块单元测试
"""
import pytest
from utils.string_helper import (
    safe_string, safe_bytes, truncate_string, sanitize_filename,
    mask_sensitive_info, format_size, format_duration,
    extract_numbers, is_json, clean_html
)
from utils.path_helper import (
    get_project_root, resolve_path, ensure_dir,
    get_data_dir, get_logs_dir
)


class TestStringHelper:
    """字符串工具测试"""

    def test_safe_string_with_str(self):
        """测试字符串转字符串"""
        assert safe_string("hello") == "hello"

    def test_safe_string_with_bytes(self):
        """测试字节转字符串"""
        assert safe_string(b"hello") == "hello"

    def test_safe_string_with_none(self):
        """测试None转字符串"""
        assert safe_string(None) == ""

    def test_safe_string_with_default(self):
        """测试带默认值的转换"""
        assert safe_string(None, default="N/A") == "N/A"

    def test_safe_bytes_with_str(self):
        """测试字符串转字节"""
        assert safe_bytes("hello") == b"hello"

    def test_truncate_string_short(self):
        """测试截断短字符串"""
        text = "short"
        assert truncate_string(text, 10) == text

    def test_truncate_string_long(self):
        """测试截断长字符串"""
        text = "this is a very long string"
        result = truncate_string(text, 10)
        assert len(result) == 10
        assert result.endswith("...")

    def test_sanitize_filename(self):
        """测试文件名清理"""
        filename = 'file/name<>.txt'
        result = sanitize_filename(filename)
        assert '<' not in result
        assert '>' not in result
        assert '/' not in result

    def test_mask_sensitive_info_email(self):
        """测试邮箱脱敏"""
        text = "Contact: user@example.com"
        result = mask_sensitive_info(text)
        assert '@' in result
        assert 'example.com' not in result

    def test_mask_sensitive_info_password(self):
        """测试密码脱敏"""
        text = "password: secret123"
        result = mask_sensitive_info(text)
        assert 'secret123' not in result
        assert '***' in result

    def test_format_size_bytes(self):
        """测试字节大小格式化"""
        assert format_size(0) == "0 B"
        assert format_size(1024) == "1.00 KB"
        assert format_size(1048576) == "1.00 MB"

    def test_format_duration(self):
        """测试时间长度格式化"""
        assert format_duration(0) == "0s"
        assert format_duration(60) == "1m"
        assert format_duration(3661) == "1h 1m 1s"

    def test_extract_numbers(self):
        """测试数字提取"""
        text = "There are 123 apples and 456 oranges"
        result = extract_numbers(text)
        assert 123 in result
        assert 456 in result

    def test_is_json_valid(self):
        """测试有效JSON检测"""
        assert is_json('{"key": "value"}') is True
        assert is_json('["item1", "item2"]') is True

    def test_is_json_invalid(self):
        """测试无效JSON检测"""
        assert is_json('not json') is False
        assert is_json('') is False

    def test_clean_html(self):
        """测试HTML清理"""
        html = "<p>Hello <b>world</b>!</p>"
        result = clean_html(html)
        assert '<' not in result
        assert 'Hello world!' in result


class TestPathHelper:
    """路径工具测试"""

    def test_get_project_root(self):
        """测试获取项目根目录"""
        root = get_project_root()
        assert root.exists()
        assert (root / 'config').exists()
        assert (root / 'utils').exists()

    def test_get_data_dir(self):
        """测试获取数据目录"""
        data_dir = get_data_dir()
        assert data_dir.name == 'data'

    def test_get_logs_dir(self):
        """测试获取日志目录"""
        logs_dir = get_logs_dir()
        assert logs_dir.name == 'logs'

    def test_resolve_path_absolute(self):
        """测试解析绝对路径"""
        absolute = "/tmp/test"
        result = resolve_path(absolute)
        assert result == absolute

    def test_resolve_path_relative(self):
        """测试解析相对路径"""
        relative = "test.txt"
        result = resolve_path(relative)
        assert result.is_absolute()

    def test_ensure_dir(self, tmp_path):
        """测试确保目录存在"""
        new_dir = tmp_path / "new" / "nested" / "dir"
        result = ensure_dir(new_dir)
        assert result.exists()
        assert result.is_dir()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
