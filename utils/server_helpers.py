#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
服务器辅助工具
提供健康检查和优雅关闭功能
"""
import signal
import sys
import logging
from typing import Callable, Dict, Any, Optional
from datetime import datetime
from functools import wraps

logger = logging.getLogger(__name__)


class GracefulShutdown:
    """
    优雅关闭管理器
    确保在接收到终止信号时正确清理资源
    """

    def __init__(self):
        self.shutdown = False
        self.callbacks = []

    def register(self, callback: Callable) -> None:
        """
        注册关闭回调函数
        :param callback: 关闭时执行的回调函数
        """
        self.callbacks.append(callback)

    def handler(self, signum, frame):
        """
        信号处理函数
        :param signum: 信号编号
        :param frame: 当前栈帧
        """
        logger.info(f"接收到信号 {signum}，准备关闭...")
        self.shutdown = True

        # 执行所有回调函数
        for callback in self.callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"执行关闭回调失败: {e}")

        sys.exit(0)

    def setup(self):
        """设置信号处理器"""
        signal.signal(signal.SIGINT, self.handler)
        signal.signal(signal.SIGTERM, self.handler)
        logger.info("优雅关闭处理器已设置")


class HealthChecker:
    """
    健康检查器
    提供服务健康状态检查功能
    """

    def __init__(self, service_name: str = "service"):
        """
        初始化健康检查器
        :param service_name: 服务名称
        """
        self.service_name = service_name
        self.start_time = datetime.now()
        self.checks: Dict[str, Callable[[], bool]] = {}

    def register_check(self, name: str, check_func: Callable[[], bool]) -> None:
        """
        注册健康检查函数
        :param name: 检查名称
        :param check_func: 检查函数，返回True表示健康
        """
        self.checks[name] = check_func

    def check(self) -> Dict[str, Any]:
        """
        执行健康检查
        :return: 健康状态字典
        """
        results = {
            'service': self.service_name,
            'status': 'healthy',
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'uptime_seconds': (datetime.now() - self.start_time).total_seconds(),
            'checks': {}
        }

        all_healthy = True
        for name, check_func in self.checks.items():
            try:
                is_healthy = check_func()
                results['checks'][name] = {
                    'status': 'pass' if is_healthy else 'fail',
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
                if not is_healthy:
                    all_healthy = False
                    results['status'] = 'unhealthy'
            except Exception as e:
                results['checks'][name] = {
                    'status': 'error',
                    'error': str(e),
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
                all_healthy = False
                results['status'] = 'error'

        return results

    def is_healthy(self) -> bool:
        """
        快速检查是否健康
        :return: 是否健康
        """
        return all(
            check_func()
            for check_func in self.checks.values()
        )


def with_timeout(timeout: int = 30):
    """
    超时装饰器
    :param timeout: 超时时间（秒）
    """
    import signal

    def decorator(func):
        def _handle_timeout(signum, frame):
            raise TimeoutError(f"函数 {func.__name__} 执行超时 ({timeout}秒)")

        @wraps(func)
        def wrapper(*args, **kwargs):
            # 设置超时信号
            old_handler = signal.signal(signal.SIGALRM, _handle_timeout)
            signal.alarm(timeout)

            try:
                result = func(*args, **kwargs)
            finally:
                # 取消超时
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old_handler)

            return result

        return wrapper
    return decorator


def retry_on_exception(
    max_retries: int = 3,
    exceptions: tuple = (Exception,),
    backoff_factor: float = 1.0
):
    """
    重试装饰器
    :param max_retries: 最大重试次数
    :param exceptions: 需要重试的异常类型
    :param backoff_factor: 退避因子
    """
    import time

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        wait_time = backoff_factor * (2 ** attempt)
                        logger.warning(
                            f"函数 {func.__name__} 执行失败 "
                            f"(尝试 {attempt + 1}/{max_retries + 1})，"
                            f"{wait_time}秒后重试: {e}"
                        )
                        time.sleep(wait_time)
                    else:
                        logger.error(
                            f"函数 {func.__name__} 执行失败，"
                            f"已达最大重试次数 {max_retries}"
                        )

            raise last_exception

        return wrapper
    return decorator


# 全局实例
_global_health_checker: Optional[HealthChecker] = None
_global_shutdown_manager: Optional[GracefulShutdown] = None


def get_health_checker(service_name: str = "service") -> HealthChecker:
    """
    获取全局健康检查器
    :param service_name: 服务名称
    :return: HealthChecker实例
    """
    global _global_health_checker
    if _global_health_checker is None:
        _global_health_checker = HealthChecker(service_name)
    return _global_health_checker


def get_shutdown_manager() -> GracefulShutdown:
    """
    获取全局关闭管理器
    :return: GracefulShutdown实例
    """
    global _global_shutdown_manager
    if _global_shutdown_manager is None:
        _global_shutdown_manager = GracefulShutdown()
    return _global_shutdown_manager


def setup_server_signals(
    service_name: str = "service",
    cleanup_callback: Callable = None
) -> tuple:
    """
    设置服务器信号处理
    :param service_name: 服务名称
    :param cleanup_callback: 清理回调函数
    :return: (HealthChecker, GracefulShutdown) 元组
    """
    health_checker = get_health_checker(service_name)
    shutdown_manager = get_shutdown_manager()

    if cleanup_callback:
        shutdown_manager.register(cleanup_callback)

    shutdown_manager.setup()

    return health_checker, shutdown_manager


if __name__ == '__main__':
    # 测试代码
    logging.basicConfig(level=logging.INFO)

    # 创建健康检查器
    checker = HealthChecker("test-service")

    # 注册检查函数
    checker.register_check("database", lambda: True)
    checker.register_check("redis", lambda: False)

    # 执行检查
    result = checker.check()
    print(json.dumps(result, indent=2))
