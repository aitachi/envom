#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
健康检查模块单元测试
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.health import (
    HealthChecker,
    HealthStatus,
    ComponentHealth,
    GracefulShutdown,
    TimeoutConfig,
    with_timeout,
    retry_on_exception,
    get_health_checker,
    get_shutdown_manager
)


class TestHealthStatus:
    """健康状态枚举测试"""

    def test_health_status_values(self):
        """测试健康状态值"""
        assert HealthStatus.HEALTHY == "healthy"
        assert HealthStatus.DEGRADED == "degraded"
        assert HealthStatus.UNHEALTHY == "unhealthy"
        assert HealthStatus.UNKNOWN == "unknown"


class TestComponentHealth:
    """组件健康状态测试"""

    def test_component_health_creation(self):
        """测试组件健康状态创建"""
        component = ComponentHealth(
            name='database',
            status=HealthStatus.HEALTHY,
            message='Connection OK'
        )
        assert component.name == 'database'
        assert component.status == HealthStatus.HEALTHY
        assert component.message == 'Connection OK'

    def test_to_dict(self):
        """测试转换为字典"""
        component = ComponentHealth(
            name='redis',
            status=HealthStatus.DEGRADED,
            message='High latency',
            response_time_ms=150,
            details={'latency_ms': 150}
        )
        result = component.to_dict()

        assert result['name'] == 'redis'
        assert result['status'] == 'degraded'
        assert result['response_time_ms'] == 150
        assert result['details']['latency_ms'] == 150


class TestHealthChecker:
    """健康检查器测试"""

    @pytest.fixture
    def checker(self):
        """健康检查器fixture"""
        return HealthChecker()

    @pytest.mark.asyncio
    async def test_register_component(self, checker):
        """测试注册组件"""
        async def mock_check():
            return ComponentHealth(
                name='test',
                status=HealthStatus.HEALTHY
            )

        checker.register_component('test', mock_check)
        assert 'test' in checker._components

    @pytest.mark.asyncio
    async def test_check_component(self, checker):
        """测试检查单个组件"""
        async def mock_check():
            return ComponentHealth(
                name='database',
                status=HealthStatus.HEALTHY,
                message='OK'
            )

        checker.register_component('database', mock_check)
        result = await checker.check_component('database')

        assert result.name == 'database'
        assert result.status == HealthStatus.HEALTHY

    @pytest.mark.asyncio
    async def test_check_all(self, checker):
        """测试检查所有组件"""
        async def db_check():
            return ComponentHealth(
                name='database',
                status=HealthStatus.HEALTHY
            )

        async def api_check():
            return ComponentHealth(
                name='api',
                status=HealthStatus.DEGRADED
            )

        checker.register_component('database', db_check)
        checker.register_component('api', api_check)

        result = await checker.check_all()

        assert 'status' in result
        assert 'timestamp' in result
        assert 'components' in result
        assert 'summary' in result
        assert result['status'] == 'degraded'  # 因为API是degraded
        assert len(result['components']) == 2

    def test_register_static_check(self, checker):
        """测试注册静态检查"""
        checker.register_static_check(
            'version',
            HealthStatus.HEALTHY,
            'v1.0.0',
            {'version': '1.0.0'}
        )
        assert 'version' in checker._static_checks

    def test_unregister(self, checker):
        """测试取消注册"""
        async def mock_check():
            return ComponentHealth(name='test', status=HealthStatus.HEALTHY)

        checker.register_component('test', mock_check)
        assert 'test' in checker._components

        checker.unregister('test')
        assert 'test' not in checker._components


class TestGracefulShutdown:
    """优雅关闭测试"""

    @pytest.fixture
    def shutdown_manager(self):
        """关闭管理器fixture"""
        return GracefulShutdown()

    def test_initial_state(self, shutdown_manager):
        """测试初始状态"""
        assert shutdown_manager.is_shutting_down() is False

    def test_signal_shutdown(self, shutdown_manager):
        """测试触发关闭信号"""
        shutdown_manager.signal_shutdown()
        assert shutdown_manager.is_shutting_down() is True

    @pytest.mark.asyncio
    async def test_wait_for_shutdown(self, shutdown_manager):
        """测试等待关闭"""
        # 在另一个任务中触发关闭
        async def trigger_after_delay():
            await asyncio.sleep(0.1)
            shutdown_manager.signal_shutdown()

        asyncio.create_task(trigger_after_delay())
        await shutdown_manager.wait_for_shutdown()
        assert shutdown_manager.is_shutting_down() is True

    def test_register_cleanup(self, shutdown_manager):
        """测试注册清理回调"""
        async def cleanup_func():
            pass

        shutdown_manager.register_cleanup(cleanup_func)
        assert cleanup_func in shutdown_manager._cleanup_callbacks


class TestTimeoutConfig:
    """超时配置测试"""

    def test_inspection_timeouts(self):
        """测试巡检超时配置"""
        assert TimeoutConfig.INSPECTION_SINGLE_SERVER_TIMEOUT == 120
        assert TimeoutConfig.INSPECTION_BATCH_TIMEOUT == 600
        assert TimeoutConfig.INSPECTION_FULL_TIMEOUT == 1800

    def test_cache_ttl(self):
        """测试缓存TTL配置"""
        assert TimeoutConfig.CACHE_SHORT_TTL == 60
        assert TimeoutConfig.CACHE_MEDIUM_TTL == 300
        assert TimeoutConfig.CACHE_LONG_TTL == 3600


class TestUtilityFunctions:
    """工具函数测试"""

    @pytest.mark.asyncio
    async def test_with_timeout_success(self):
        """测试带超时的成功执行"""
        async def quick_task():
            return "success"

        result = await with_timeout(quick_task(), timeout=1.0)
        assert result == "success"

    @pytest.mark.asyncio
    async def test_with_timeout_default(self):
        """测试带超时的默认返回值"""
        async def slow_task():
            await asyncio.sleep(2)
            return "late"

        result = await with_timeout(slow_task(), timeout=0.5, default="timeout")
        assert result == "timeout"

    @pytest.mark.asyncio
    async def test_with_timeout_raise(self):
        """测试带超时的异常抛出"""
        async def slow_task():
            await asyncio.sleep(2)
            return "late"

        with pytest.raises(asyncio.TimeoutError):
            await with_timeout(slow_task(), timeout=0.5, raise_on_timeout=True)

    @pytest.mark.asyncio
    async def test_retry_on_exception_success(self):
        """测试重试成功"""
        attempts = [0]

        async def flaky_task():
            attempts[0] += 1
            if attempts[0] < 3:
                raise ValueError("Not yet")
            return "success"

        result = await retry_on_exception(
            flaky_task,
            max_retries=3,
            retry_delay=0.1
        )
        assert result == "success"
        assert attempts[0] == 3

    @pytest.mark.asyncio
    async def test_retry_on_exception_failure(self):
        """测试重试失败"""
        async def failing_task():
            raise ValueError("Always fails")

        with pytest.raises(ValueError):
            await retry_on_exception(
                failing_task,
                max_retries=2,
                retry_delay=0.1
            )


class TestGlobalInstances:
    """全局实例测试"""

    def test_get_health_checker(self):
        """测试获取全局健康检查器"""
        checker1 = get_health_checker()
        checker2 = get_health_checker()
        assert checker1 is checker2  # 应该返回同一个实例

    def test_get_shutdown_manager(self):
        """测试获取全局关闭管理器"""
        manager1 = get_shutdown_manager()
        manager2 = get_shutdown_manager()
        assert manager1 is manager2  # 应该返回同一个实例


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
