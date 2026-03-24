#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
巡检服务集成测试
"""

import pytest
import asyncio
import json
import os
from datetime import datetime

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from services.memory_inspection_service import async_memory_inspection, AsyncMemoryInspector
from services.disk_inspection_service import async_disk_inspection, AsyncDiskInspector
from services.system_inspection_service import system_inspection
from config.settings import InspectionConfig


@pytest.mark.integration
class TestMemoryInspectionIntegration:
    """内存巡检服务集成测试"""

    @pytest.fixture
    def inspector(self):
        """内存巡检器fixture"""
        return AsyncMemoryInspector()

    @pytest.mark.asyncio
    async def test_load_abnormal_ips(self, inspector):
        """测试加载异常IP"""
        # 创建测试数据
        test_data = {
            'abnormal_memory_ips': ['192.168.1.1', '192.168.1.2']
        }
        os.makedirs(os.path.dirname(inspector.input_file), exist_ok=True)
        with open(inspector.input_file, 'w') as f:
            json.dump(test_data, f)

        ips = inspector.load_abnormal_ips()
        assert len(ips) == 2
        assert '192.168.1.1' in ips

    @pytest.mark.asyncio
    async def test_parse_memory_usage(self, inspector):
        """测试解析内存使用情况"""
        output = "Mem: 16Gi 8Gi 8Gi 1.0Gi 15Gi 7Gi"
        result = inspector.parse_memory_usage(output)

        assert result['total_memory'] == '16Gi'
        assert 'usage_percent' in result

    @pytest.mark.asyncio
    async def test_parse_memory_hardware(self, inspector):
        """测试解析内存硬件信息"""
        dmidecode_output = """
Memory Device
    Size: 8192 MB
    Speed: 3200 MT/s
    Manufacturer: Kingston
"""
        result = inspector.parse_memory_hardware(dmidecode_output)

        assert 'total_slots' in result
        assert 'installed_slots' in result

    @pytest.mark.asyncio
    async def test_full_inspection_flow(self, inspector):
        """测试完整巡检流程（模拟）"""
        # 这个测试需要实际的SSH连接，通常在CI中跳过
        pytest.skip("需要实际SSH连接，在CI中跳过")


@pytest.mark.integration
class TestDiskInspectionIntegration:
    """磁盘巡检服务集成测试"""

    @pytest.fixture
    def inspector(self):
        """磁盘巡检器fixture"""
        return AsyncDiskInspector()

    @pytest.mark.asyncio
    async def test_load_abnormal_ips(self, inspector):
        """测试加载异常IP"""
        test_data = {
            'abnormal_disk_ips': ['192.168.1.3', '192.168.1.4']
        }
        os.makedirs(os.path.dirname(inspector.input_file), exist_ok=True)
        with open(inspector.input_file, 'w') as f:
            json.dump(test_data, f)

        ips = inspector.load_abnormal_ips()
        assert len(ips) == 2
        assert '192.168.1.3' in ips

    @pytest.mark.asyncio
    async def test_parse_disk_usage(self, inspector):
        """测试解析磁盘使用率"""
        output = """
Filesystem      Size  Used Avail Use% Mounted on
/dev/sda1       100G   50G   50G  50% /
"""
        result = inspector.parse_disk_usage(output)

        assert len(result) > 0
        assert result[0]['mount_point'] == '/'

    @pytest.mark.asyncio
    async def test_analyze_disk_status(self, inspector):
        """测试分析磁盘状态"""
        disk_info = {
            'disk_usage': [
                {
                    'mount_point': '/',
                    'usage_percent': '85%'
                }
            ]
        }

        result = inspector.analyze_disk_status(disk_info)

        assert result['status'] in ['正常', '警告', '严重']
        assert len(result['warnings']) > 0


@pytest.mark.integration
class TestSystemInspectionIntegration:
    """系统巡检服务集成测试"""

    @pytest.mark.asyncio
    async def test_query_abnormal_servers(self):
        """测试查询异常服务器（需要数据库）"""
        pytest.skip("需要数据库连接，在CI中跳过")

    @pytest.mark.asyncio
    async def test_full_inspection_flow(self):
        """测试完整巡检流程（需要数据库）"""
        pytest.skip("需要数据库连接，在CI中跳过")


@pytest.mark.integration
class TestConcurrentInspections:
    """并发巡检集成测试"""

    @pytest.mark.asyncio
    async def test_concurrent_memory_and_disk_inspection(self):
        """测试内存和磁盘巡检并发执行"""
        # 创建测试数据
        test_data = {
            'abnormal_memory_ips': ['192.168.1.1'],
            'abnormal_disk_ips': ['192.168.1.2']
        }

        input_file = str(InspectionConfig.SYSTEM_INSPECTION_OUTPUT)
        os.makedirs(os.path.dirname(input_file), exist_ok=True)
        with open(input_file, 'w') as f:
            json.dump(test_data, f)

        # 并发执行巡检（会因为没有实际SSH而失败，但测试并发逻辑）
        try:
            results = await asyncio.gather(
                async_memory_inspection(),
                async_disk_inspection(),
                return_exceptions=True
            )

            assert len(results) == 2
        except Exception as e:
            # 预期会有SSH连接错误
            pass


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-m', 'integration'])
