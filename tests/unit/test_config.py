#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置模块单元测试
"""
import pytest
import os
from pathlib import Path
from config.settings import (
    get_env, get_env_int, get_env_bool, get_env_list,
    DatabaseConfig, SSHConfig, WeChatConfig,
    validate_config, ConfigurationError
)


class TestEnvironmentVariables:
    """环境变量测试"""

    def test_get_env_existing(self, monkeypatch):
        """测试获取存在的环境变量"""
        monkeypatch.setenv('TEST_VAR', 'test_value')
        assert get_env('TEST_VAR') == 'test_value'

    def test_get_env_default(self, monkeypatch):
        """测试获取不存在的环境变量返回默认值"""
        assert get_env('NONEXISTENT_VAR', 'default') == 'default'

    def test_get_env_required(self, monkeypatch):
        """测试必需环境变量"""
        with pytest.raises(ConfigurationError):
            get_env('NONEXISTENT_VAR', required=True)

    def test_get_env_int(self, monkeypatch):
        """测试获取整数环境变量"""
        monkeypatch.setenv('TEST_INT', '123')
        assert get_env_int('TEST_INT') == 123

    def test_get_env_int_default(self):
        """测试获取整数环境变量默认值"""
        assert get_env_int('NONEXISTENT_INT') == 0

    def test_get_env_bool_true(self, monkeypatch):
        """测试获取布尔环境变量（真）"""
        monkeypatch.setenv('TEST_BOOL', 'true')
        assert get_env_bool('TEST_BOOL') is True

    def test_get_env_bool_false(self, monkeypatch):
        """测试获取布尔环境变量（假）"""
        monkeypatch.setenv('TEST_BOOL', 'false')
        assert get_env_bool('TEST_BOOL') is False

    def test_get_env_list(self, monkeypatch):
        """测试获取列表环境变量"""
        monkeypatch.setenv('TEST_LIST', 'item1,item2,item3')
        result = get_env_list('TEST_LIST')
        assert result == ['item1', 'item2', 'item3']


class TestDatabaseConfig:
    """数据库配置测试"""

    def test_database_config_to_dict(self):
        """测试数据库配置转字典"""
        config = DatabaseConfig.to_dict()
        assert 'host' in config
        assert 'port' in config
        assert 'user' in config
        assert 'database' in config

    def test_database_config_defaults(self):
        """测试数据库配置默认值"""
        assert DatabaseConfig.PORT == 3306
        assert DatabaseConfig.CHARSET == 'utf8mb4'


class TestSSHConfig:
    """SSH配置测试"""

    def test_ssh_config_load_configs(self):
        """测试加载SSH配置"""
        configs = SSHConfig.load_configs()
        assert isinstance(configs, dict)

    def test_ssh_config_get_config(self):
        """测试获取指定IP的SSH配置"""
        configs = SSHConfig.load_configs()
        if configs:
            ip = list(configs.keys())[0]
            config = SSHConfig.get_config(ip)
            assert config is not None

    def test_ssh_config_get_all_ips(self):
        """测试获取所有配置的IP列表"""
        ips = SSHConfig.get_all_ips()
        assert isinstance(ips, list)


class TestWeChatConfig:
    """企业微信配置测试"""

    def test_wechat_config_defaults(self):
        """测试企业微信配置默认值"""
        assert WeChatConfig.TOKEN_CACHE_TTL == 7200
        assert WeChatConfig.MESSAGE_RETRY_COUNT == 3


class TestConfigValidation:
    """配置验证测试"""

    def test_validate_config(self):
        """测试配置验证"""
        result = validate_config()
        assert 'valid' in result
        assert 'warnings' in result
        assert 'errors' in result


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
