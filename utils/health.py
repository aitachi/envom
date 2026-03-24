#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
健康检查和优雅关闭模块
提供统一的健康检查端点、优雅关闭处理和超时配置
"""
import asyncio
import signal
import logging
import time
from typing import Dict, Any, Optional, Callable, Awaitable, List
from datetime import datetime
from contextlib import asynccontextmanager
from enum import Enum

from utils.exceptions import BaseEnvomException
from utils.logger import setup_logger

logger = setup_logger(__name__)


class HealthStatus(str, Enum):
    """健康状态枚举"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class ComponentHealth:
    """组件健康状态"""

    def __init__(
        self,
        name: str,
        status: HealthStatus = HealthStatus.UNKNOWN,
        message: str = "",
        response_time_ms: float = 0,
        details: Dict[str, Any] = None
    ):
        self.name = name
        self.status = status
        self.message = message
        self.response_time_ms = response_time_ms
        self.details = details or {}
        self.last_check_time = datetime.now()

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'name': self.name,
            'status': self.status.value,
            'message': self.message,
            'response_time_ms': self.response_time_ms,
            'details': self.details,
            'last_check': self.last_check_time.strftime('%Y-%m-%d %H:%M:%S')
        }


class HealthChecker:
    """
    健康检查器
    提供系统各组件的健康状态检查功能
    """

    def __init__(self):
        self._components: Dict[str, Callable[[], Awaitable[ComponentHealth]]] = {}
        self._static_checks: Dict[str, ComponentHealth] = {}
        self._last_check: Optional[datetime] = None
        self._check_interval = 60  # 默认检查间隔（秒）

    def register_component(
        self,
        name: str,
        check_func: Callable[[], Awaitable[ComponentHealth]]
    ) -> None:
        """
        注册组件健康检查函数
        :param name: 组件名称
        :param check_func: 异步检查函数，返回ComponentHealth
        """
        self._components[name] = check_func
        logger.info(f"注册健康检查组件: {name}")

    def register_static_check(
        self,
        name: str,
        status: HealthStatus = HealthStatus.UNKNOWN,
        message: str = "",
        details: Dict[str, Any] = None
    ) -> None:
        """
        注册静态健康检查
        :param name: 组件名称
        :param status: 健康状态
        :param message: 状态消息
        :param details: 详细信息
        """
        self._static_checks[name] = ComponentHealth(
            name=name,
            status=status,
            message=message,
            details=details
        )
        logger.info(f"注册静态健康检查: {name} - {status.value}")

    def unregister(self, name: str) -> None:
        """取消注册组件"""
        if name in self._components:
            del self._components[name]
            logger.info(f"取消注册健康检查组件: {name}")

    async def check_component(self, name: str) -> ComponentHealth:
        """
        检查单个组件
        :param name: 组件名称
        :return: 组件健康状态
        """
        if name in self._components:
            try:
                start_time = time.time()
                health = await self._components[name]()
                health.response_time_ms = (time.time() - start_time) * 1000
                health.last_check_time = datetime.now()
                return health
            except Exception as e:
                logger.error(f"检查组件 {name} 时出错: {e}")
                return ComponentHealth(
                    name=name,
                    status=HealthStatus.UNHEALTHY,
                    message=f"检查失败: {str(e)}"
                )
        elif name in self._static_checks:
            return self._static_checks[name]
        else:
            return ComponentHealth(
                name=name,
                status=HealthStatus.UNKNOWN,
                message="未注册的组件"
            )

    async def check_all(self) -> Dict[str, Any]:
        """
        检查所有组件
        :return: 整体健康状态
        """
        self._last_check = datetime.now()
        results = {}

        # 并发检查所有动态组件
        tasks = [
            self.check_component(name)
            for name in self._components.keys()
        ]
        component_healths = await asyncio.gather(*tasks, return_exceptions=True)

        for name, health in zip(self._components.keys(), component_healths):
            if isinstance(health, Exception):
                results[name] = ComponentHealth(
                    name=name,
                    status=HealthStatus.UNHEALTHY,
                    message=f"检查异常: {str(health)}"
                ).to_dict()
            else:
                results[name] = health.to_dict()

        # 添加静态检查
        for name, health in self._static_checks.items():
            results[name] = health.to_dict()

        # 确定整体状态
        overall_status = self._determine_overall_status(results)

        return {
            'status': overall_status.value,
            'timestamp': self._last_check.strftime('%Y-%m-%d %H:%M:%S'),
            'components': results,
            'summary': self._generate_summary(results)
        }

    def _determine_overall_status(self, results: Dict[str, Any]) -> HealthStatus:
        """根据组件状态确定整体状态"""
        has_unhealthy = any(
            r['status'] == HealthStatus.UNHEALTHY.value
            for r in results.values()
        )
        has_degraded = any(
            r['status'] == HealthStatus.DEGRADED.value
            for r in results.values()
        )

        if has_unhealthy:
            return HealthStatus.UNHEALTHY
        elif has_degraded:
            return HealthStatus.DEGRADED
        else:
            return HealthStatus.HEALTHY

    def _generate_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """生成健康摘要"""
        summary = {
            'total': len(results),
            'healthy': 0,
            'degraded': 0,
            'unhealthy': 0,
            'unknown': 0
        }

        for result in results.values():
            status = result['status']
            if status in summary:
                summary[status] += 1

        return summary


# 全局健康检查器实例
_health_checker: Optional[HealthChecker] = None


def get_health_checker() -> HealthChecker:
    """获取全局健康检查器实例"""
    global _health_checker
    if _health_checker is None:
        _health_checker = HealthChecker()
    return _health_checker


class GracefulShutdown:
    """
    优雅关闭管理器
    处理系统关闭信号，确保资源正确释放
    """

    def __init__(self):
        self._shutdown_event = asyncio.Event()
        self._cleanup_callbacks: List[Callable[[], Awaitable[None]]] = []
        self._shutdown_hooks: List[Callable[[], None]] = []
        self._is_shutting_down = False
        self._logger = setup_logger(__name__)

    def register_cleanup(self, callback: Callable[[], Awaitable[None]]) -> None:
        """
        注册清理回调
        :param callback: 异步清理函数
        """
        self._cleanup_callbacks.append(callback)
        self._logger.info(f"注册清理回调: {callback.__name__}")

    def register_shutdown_hook(self, hook: Callable[[], None]) -> None:
        """
        注册关闭钩子（同步）
        :param hook: 同步钩子函数
        """
        self._shutdown_hooks.append(hook)
        self._logger.info(f"注册关闭钩子: {hook.__name__}")

    def is_shutting_down(self) -> bool:
        """是否正在关闭"""
        return self._is_shutting_down

    async def wait_for_shutdown(self) -> None:
        """等待关闭信号"""
        await self._shutdown_event.wait()

    def signal_shutdown(self) -> None:
        """触发关闭信号"""
        if not self._is_shutting_down:
            self._is_shutting_down = True
            self._shutdown_event.set()
            self._logger.info("接收到关闭信号")

    async def cleanup(self, timeout: float = 30.0) -> None:
        """
        执行所有清理操作
        :param timeout: 清理超时时间（秒）
        """
        self._logger.info("开始执行清理操作...")

        # 执行异步清理回调
        for callback in self._cleanup_callbacks:
            try:
                await asyncio.wait_for(callback(), timeout=timeout)
                self._logger.info(f"清理完成: {callback.__name__}")
            except asyncio.TimeoutError:
                self._logger.warning(f"清理超时: {callback.__name__}")
            except Exception as e:
                self._logger.error(f"清理失败 {callback.__name__}: {e}")

        # 执行同步关闭钩子
        for hook in self._shutdown_hooks:
            try:
                hook()
                self._logger.info(f"钩子执行完成: {hook.__name__}")
            except Exception as e:
                self._logger.error(f"钩子执行失败 {hook.__name__}: {e}")

        self._logger.info("清理操作完成")

    def setup_signal_handlers(self) -> None:
        """设置信号处理器"""
        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                signal.signal(sig, self._signal_handler)
            except ValueError:
                # 信号在Windows上可能不可用
                pass

    def _signal_handler(self, signum, frame) -> None:
        """信号处理函数"""
        sig_name = signal.Signals(signum).name
        self._logger.info(f"接收到信号: {sig_name} ({signum})")
        self.signal_shutdown()


# 全局关闭管理器实例
_shutdown_manager: Optional[GracefulShutdown] = None


def get_shutdown_manager() -> GracefulShutdown:
    """获取全局关闭管理器实例"""
    global _shutdown_manager
    if _shutdown_manager is None:
        _shutdown_manager = GracefulShutdown()
    return _shutdown_manager


def setup_server_signals() -> GracefulShutdown:
    """
    设置服务器信号处理
    :return: 关闭管理器实例
    """
    manager = get_shutdown_manager()
    manager.setup_signal_handlers()
    return manager


class TimeoutConfig:
    """
    统一超时配置
    集中管理系统中所有超时设置
    """

    # HTTP请求超时
    HTTP_REQUEST_TIMEOUT = 30
    HTTP_LONG_REQUEST_TIMEOUT = 180  # AI请求等长请求
    HTTP_SHORT_REQUEST_TIMEOUT = 10  # 快速请求

    # 数据库超时
    DB_CONNECT_TIMEOUT = 10
    DB_QUERY_TIMEOUT = 30
    DB_TRANSACTION_TIMEOUT = 60

    # SSH超时
    SSH_CONNECT_TIMEOUT = 15
    SSH_COMMAND_TIMEOUT = 30
    SSH_LONG_COMMAND_TIMEOUT = 300  # 长时间运行的命令

    # AI分析超时
    AI_ANALYSIS_TIMEOUT = 180
    AI_QUICK_ANALYSIS_TIMEOUT = 30

    # 服务超时
    SERVICE_DEFAULT_TIMEOUT = 60
    SERVICE_LONG_TIMEOUT = 300
    SERVICE_QUICK_TIMEOUT = 10

    # 巡检超时
    INSPECTION_SINGLE_SERVER_TIMEOUT = 120
    INSPECTION_BATCH_TIMEOUT = 600
    INSPECTION_FULL_TIMEOUT = 1800

    # 文件操作超时
    FILE_READ_TIMEOUT = 30
    FILE_WRITE_TIMEOUT = 30

    # 缓存TTL
    CACHE_SHORT_TTL = 60  # 1分钟
    CACHE_MEDIUM_TTL = 300  # 5分钟
    CACHE_LONG_TTL = 3600  # 1小时


async def with_timeout(
    coro: Awaitable,
    timeout: float,
    default: Any = None,
    raise_on_timeout: bool = False
) -> Any:
    """
    为协程添加超时控制
    :param coro: 协程对象
    :param timeout: 超时时间（秒）
    :param default: 超时时的默认返回值
    :param raise_on_timeout: 是否在超时时抛出异常
    :return: 协程结果或默认值
    """
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except asyncio.TimeoutError:
        if raise_on_timeout:
            raise
        logger.warning(f"操作超时（{timeout}秒），返回默认值")
        return default


async def retry_on_exception(
    coro_func: Callable[[], Awaitable],
    max_retries: int = 3,
    retry_delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: tuple = (Exception,)
) -> Any:
    """
    带重试的协程执行
    :param coro_func: 返回协程的函数
    :param max_retries: 最大重试次数
    :param retry_delay: 初始重试延迟（秒）
    :param backoff_factor: 退避因子
    :param exceptions: 需要重试的异常类型
    :return: 协程结果
    """
    last_exception = None
    current_delay = retry_delay

    for attempt in range(max_retries + 1):
        try:
            return await coro_func()
        except exceptions as e:
            last_exception = e
            if attempt < max_retries:
                logger.warning(
                    f"操作失败（尝试 {attempt + 1}/{max_retries + 1}）: {e}，"
                    f"{current_delay}秒后重试..."
                )
                await asyncio.sleep(current_delay)
                current_delay *= backoff_factor
            else:
                logger.error(f"操作失败，已达到最大重试次数 ({max_retries})")

    raise last_exception


@asynccontextmanager
async def health_check_context(
    component_name: str,
    health_checker: HealthChecker = None
):
    """
    健康检查上下文管理器
    自动注册和注销临时健康检查
    :param component_name: 组件名称
    :param health_checker: 健康检查器实例
    """
    if health_checker is None:
        health_checker = get_health_checker()

    status_holder = {'status': HealthStatus.HEALTHY}

    async def temp_check():
        return ComponentHealth(
            name=component_name,
            status=status_holder['status'],
            message="组件运行中"
        )

    health_checker.register_component(component_name, temp_check)
    try:
        yield status_holder
    finally:
        health_checker.unregister(component_name)


# ==================== FastAPI集成 ====================

async def create_health_check_response() -> Dict[str, Any]:
    """
    创建健康检查响应（用于FastAPI端点）
    :return: 健康状态字典
    """
    checker = get_health_checker()
    return await checker.check_all()


def create_liveness_response() -> Dict[str, Any]:
    """
    创建存活检查响应（用于Kubernetes liveness probe）
    :return: 存活状态字典
    """
    return {
        'status': 'alive',
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }


def create_readiness_response() -> Dict[str, Any]:
    """
    创建就绪检查响应（用于Kubernetes readiness probe）
    :return: 就绪状态字典
    """
    shutdown_manager = get_shutdown_manager()
    is_ready = not shutdown_manager.is_shutting_down()

    return {
        'status': 'ready' if is_ready else 'not_ready',
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }


# ==================== 预定义的健康检查函数 ====================

async def check_database() -> ComponentHealth:
    """数据库健康检查"""
    try:
        from utils.database import get_connection
        conn = get_connection()
        if conn:
            conn.close()
            return ComponentHealth(
                name='database',
                status=HealthStatus.HEALTHY,
                message='数据库连接正常'
            )
        else:
            return ComponentHealth(
                name='database',
                status=HealthStatus.UNHEALTHY,
                message='无法获取数据库连接'
            )
    except Exception as e:
        return ComponentHealth(
            name='database',
            status=HealthStatus.UNHEALTHY,
            message=f'数据库检查失败: {str(e)}'
        )


async def check_ai_service() -> ComponentHealth:
    """AI服务健康检查"""
    try:
        from utils.http_client import LLMClient
        async with LLMClient(timeout=10) as client:
            is_connected = await client.test_connection()
            if is_connected:
                return ComponentHealth(
                    name='ai_service',
                    status=HealthStatus.HEALTHY,
                    message='AI服务连接正常'
                )
            else:
                return ComponentHealth(
                    name='ai_service',
                    status=HealthStatus.DEGRADED,
                    message='AI服务连接测试失败'
                )
    except Exception as e:
        return ComponentHealth(
            name='ai_service',
            status=HealthStatus.UNHEALTHY,
            message=f'AI服务检查失败: {str(e)}'
        )


async def check_filesystem() -> ComponentHealth:
    """文件系统健康检查"""
    try:
        from pathlib import Path
        from config.settings import SERVICES_DATA_DIR, LOGS_DIR

        checks = []

        # 检查数据目录
        data_dir = Path(SERVICES_DATA_DIR)
        if data_dir.exists() and data_dir.is_dir():
            checks.append(('data_dir', True))
        else:
            checks.append(('data_dir', False))

        # 检查日志目录
        logs_dir = Path(LOGS_DIR)
        if logs_dir.exists() and logs_dir.is_dir():
            checks.append(('logs_dir', True))
        else:
            checks.append(('logs_dir', False))

        # 检查写权限
        test_file = data_dir / '.write_test'
        try:
            test_file.touch()
            test_file.unlink()
            checks.append(('write_permission', True))
        except Exception:
            checks.append(('write_permission', False))

        all_ok = all(result for _, result in checks)

        return ComponentHealth(
            name='filesystem',
            status=HealthStatus.HEALTHY if all_ok else HealthStatus.DEGRADED,
            message='文件系统检查通过' if all_ok else '文件系统存在问题',
            details=dict(checks)
        )
    except Exception as e:
        return ComponentHealth(
            name='filesystem',
            status=HealthStatus.UNHEALTHY,
            message=f'文件系统检查失败: {str(e)}'
        )


def setup_default_health_checks() -> None:
    """设置默认的健康检查"""
    checker = get_health_checker()

    # 注册默认健康检查
    checker.register_component('database', check_database)
    checker.register_component('ai_service', check_ai_service)
    checker.register_component('filesystem', check_filesystem)

    # 注册静态检查
    checker.register_static_check(
        'app_info',
        status=HealthStatus.HEALTHY,
        message='企业微信智能运维助手系统',
        details={'version': '3.0.0', 'stage': 'refactoring'}
    )


if __name__ == '__main__':
    # 测试代码
    async def main():
        print("健康检查模块测试")
        print("=" * 50)

        # 设置默认健康检查
        setup_default_health_checks()

        # 执行健康检查
        checker = get_health_checker()
        result = await checker.check_all()

        print(f"\n整体状态: {result['status']}")
        print(f"检查时间: {result['timestamp']}")
        print(f"\n摘要: {result['summary']}")

        print("\n组件详情:")
        for name, component in result['components'].items():
            print(f"  {name}: {component['status']} - {component['message']}")

        # 测试超时配置
        print("\n\n超时配置:")
        print(f"HTTP请求超时: {TimeoutConfig.HTTP_REQUEST_TIMEOUT}秒")
        print(f"SSH连接超时: {TimeoutConfig.SSH_CONNECT_TIMEOUT}秒")
        print(f"数据库查询超时: {TimeoutConfig.DB_QUERY_TIMEOUT}秒")

        # 测试优雅关闭
        print("\n\n优雅关闭测试:")
        shutdown_manager = get_shutdown_manager()
        shutdown_manager.setup_signal_handlers()
        print("信号处理器已设置（按Ctrl+C测试）")

        # 等待一段时间
        await asyncio.sleep(1)

    asyncio.run(main())
