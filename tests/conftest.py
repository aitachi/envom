#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pytest配置文件
提供测试夹具和配置
"""
import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


import pytest
from unittest.mock import Mock, MagicMock
from datetime import datetime


@pytest.fixture
def mock_db_config():
    """模拟数据库配置"""
    return {
        'host': 'localhost',
        'port': 3306,
        'user': 'test_user',
        'password': 'test_password',
        'database': 'test_db',
        'charset': 'utf8mb4'
    }


@pytest.fixture
def mock_ssh_config():
    """模拟SSH配置"""
    return {
        'username': 'test_user',
        'password': 'test_password'
    }


@pytest.fixture
def mock_wechat_config():
    """模拟企业微信配置"""
    return {
        'corp_id': 'test_corp_id',
        'corp_secret': 'test_corp_secret',
        'agent_id': 'test_agent_id',
        'token': 'test_token',
        'encoding_aes_key': 'test_encoding_aes_key'
    }


@pytest.fixture
def sample_inspection_data():
    """示例巡检数据"""
    return {
        'generation_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'abnormal_memory_ips': ['192.168.1.1', '192.168.1.2'],
        'abnormal_disk_ips': ['192.168.1.3'],
        'query_parameters': {
            'hours': 6,
            'memory_threshold': 80,
            'disk_threshold': 85
        }
    }


@pytest.fixture
def sample_memory_info():
    """示例内存信息"""
    return {
        'ip': '192.168.1.1',
        'memory_usage': {
            'total_memory': '16Gi',
            'used_memory': '14Gi',
            'available_memory': '2Gi',
            'usage_percent': 87.5
        },
        'hardware_info': {
            'total_slots': 4,
            'installed_slots': 2,
            'empty_slots': 2,
            'total_installed_memory_gb': 16
        },
        'motherboard_info': {
            'manufacturer': 'Test Manufacturer',
            'product_name': 'Test Board',
            'chipset': 'Z490',
            'max_total_memory': '128GB'
        }
    }


@pytest.fixture
def mock_ssh_client():
    """模拟SSH客户端"""
    client = MagicMock()
    client.execute_command = MagicMock(return_value=('test output', '', 0))
    client.connect = MagicMock()
    client.is_connected = MagicMock(return_value=True)
    return client


@pytest.fixture
def mock_database_connection():
    """模拟数据库连接"""
    connection = MagicMock()
    cursor = MagicMock()
    cursor.execute = MagicMock()
    cursor.fetchone = MagicMock(return_value={'count': 1})
    cursor.fetchall = MagicMock(return_value=[])
    cursor.lastrowid = 1
    cursor.rowcount = 1
    connection.cursor = MagicMock(return_value=cursor)
    connection.commit = MagicMock()
    connection.rollback = MagicMock()
    connection.close = MagicMock()
    return connection


@pytest.fixture
def temp_data_dir(tmp_path):
    """临时数据目录"""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    return data_dir


@pytest.fixture
def mock_env_vars(monkeypatch):
    """设置测试环境变量"""
    monkeypatch.setenv('DB_HOST', 'localhost')
    monkeypatch.setenv('DB_USER', 'test_user')
    monkeypatch.setenv('DB_PASSWORD', 'test_password')
    monkeypatch.setenv('DB_NAME', 'test_db')
    monkeypatch.setenv('WECHAT_CORP_ID', 'test_corp_id')
    monkeypatch.setenv('WECHAT_CORP_SECRET', 'test_corp_secret')
    monkeypatch.setenv('WECHAT_AGENT_ID', 'test_agent_id')
    monkeypatch.setenv('DEBUG', 'true')


# 测试标记
pytestmark = [
    pytest.mark.unit,
]


def pytest_configure(config):
    """Pytest配置"""
    config.addinivalue_line(
        "markers", "unit: 单元测试"
    )
    config.addinivalue_line(
        "markers", "integration: 集成测试"
    )
    config.addinivalue_line(
        "markers", "slow: 慢速测试"
    )
    config.addinivalue_line(
        "markers", "ssh: 需要SSH连接的测试"
    )
    config.addinivalue_line(
        "markers", "database: 需要数据库连接的测试"
    )
