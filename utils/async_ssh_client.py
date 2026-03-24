#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
异步SSH客户端池模块
提供并发SSH连接和命令执行功能
"""
import asyncio
import paramiko
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional, Tuple, Any, Callable
from datetime import datetime
import logging
from contextlib import asynccontextmanager

from config.settings import SSHConfig
from utils.exceptions import (
    SSHConnectionError,
    SSHAuthenticationError,
    SSHCommandError,
    SSHConfigNotFoundError,
    SSHTimeoutError,
)

logger = logging.getLogger(__name__)


class AsyncSSHClient:
    """
    异步SSH客户端
    使用线程池在异步上下文中执行同步SSH操作
    """

    def __init__(
        self,
        host: str,
        config: Dict[str, str] = None,
        executor: ThreadPoolExecutor = None
    ):
        """
        初始化异步SSH客户端
        :param host: 目标主机IP
        :param config: SSH配置字典
        :param executor: 线程池执行器
        """
        self.host = host
        self.config = config or SSHConfig.get_config(host)
        self.executor = executor
        self.client: Optional[paramiko.SSHClient] = None
        self._connected = False
        self._lock = asyncio.Lock()

        if not self.config:
            raise SSHConfigNotFoundError(host)

    async def connect(self, timeout: int = None) -> None:
        """
        异步建立SSH连接
        :param timeout: 连接超时时间（秒）
        """
        async with self._lock:
            if self._connected:
                return

            timeout = timeout or SSHConfig.CONNECT_TIMEOUT

            def _connect():
                try:
                    self.client = paramiko.SSHClient()

                    if SSHConfig.HOST_KEY_POLICY == 'RejectPolicy':
                        self.client.set_missing_host_key_policy(paramiko.RejectPolicy())
                    else:
                        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

                    connect_kwargs = {
                        'hostname': self.host,
                        'port': 22,
                        'username': self.config.get('username', 'root'),
                        'timeout': timeout,
                    }

                    key_filename = self.config.get('key_filename')
                    if key_filename:
                        connect_kwargs['key_filename'] = key_filename
                    else:
                        password = self.config.get('password')
                        if password:
                            connect_kwargs['password'] = password

                    self.client.connect(**connect_kwargs)
                    return True
                except paramiko.AuthenticationException:
                    raise SSHAuthenticationError(
                        self.host,
                        self.config.get('username', 'root')
                    )
                except paramiko.SSHException as e:
                    raise SSHConnectionError(self.host, self.config.get('username', 'root'), str(e))
                except Exception as e:
                    raise SSHConnectionError(self.host, self.config.get('username', 'root'), str(e))

            loop = asyncio.get_event_loop()

            # 使用线程池执行同步连接操作
            executor = self.executor or ThreadPoolExecutor(max_workers=1)
            try:
                await loop.run_in_executor(executor, _connect)
                self._connected = True
                logger.info(f"异步SSH连接成功: {self.host}")
            finally:
                if not self.executor:  # 只关闭我们创建的执行器
                    executor.shutdown(wait=False)

    async def disconnect(self) -> None:
        """异步断开SSH连接"""
        async with self._lock:
            if self.client:
                def _close():
                    try:
                        self.client.close()
                    except Exception:
                        pass

                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, _close)
                self.client = None
            self._connected = False

    async def execute_command(
        self,
        command: str,
        timeout: int = None,
        raise_on_error: bool = False
    ) -> Tuple[Optional[str], Optional[str], int]:
        """
        异步执行SSH命令
        :param command: 要执行的命令
        :param timeout: 命令超时时间（秒）
        :param raise_on_error: 是否在命令失败时抛出异常
        :return: (stdout, stderr, exit_code) 元组
        """
        timeout = timeout or SSHConfig.COMMAND_TIMEOUT

        if not self._connected:
            await self.connect()

        def _execute():
            try:
                stdin, stdout, stderr = self.client.exec_command(command, timeout=timeout)
                exit_code = stdout.channel.recv_exit_status()

                stdout_str = stdout.read().decode('utf-8')
                stderr_str = stderr.read().decode('utf-8')

                if exit_code != 0 and raise_on_error:
                    raise SSHCommandError(
                        self.host,
                        command,
                        exit_code,
                        stderr_str or stdout_str
                    )

                return stdout_str, stderr_str, exit_code
            except paramiko.SSHException as e:
                if 'timeout' in str(e).lower():
                    raise SSHTimeoutError(self.host, command, timeout)
                raise SSHCommandError(self.host, command, details=str(e))

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _execute)

    async def execute_commands(
        self,
        commands: List[str],
        timeout: int = None,
        raise_on_error: bool = False
    ) -> List[Dict[str, Any]]:
        """
        批量执行SSH命令（串行）
        :param commands: 命令列表
        :param timeout: 命令超时时间（秒）
        :param raise_on_error: 是否在命令失败时抛出异常
        :return: 结果列表
        """
        results = []
        for command in commands:
            try:
                stdout, stderr, exit_code = await self.execute_command(
                    command, timeout, raise_on_error
                )
                results.append({
                    'command': command,
                    'stdout': stdout,
                    'stderr': stderr,
                    'exit_code': exit_code,
                    'success': exit_code == 0,
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
            except SSHCommandError as e:
                results.append({
                    'command': command,
                    'stdout': None,
                    'stderr': str(e),
                    'exit_code': -1,
                    'success': False,
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'error': str(e)
                })

        return results

    async def test_connection(self) -> bool:
        """
        测试SSH连接
        :return: 连接成功返回True
        """
        try:
            if not self._connected:
                await self.connect()
            stdout, _, exit_code = await self.execute_command('echo "test"', timeout=5)
            return exit_code == 0 and 'test' in stdout
        except Exception as e:
            logger.warning(f"SSH连接测试失败: {self.host} - {e}")
            return False

    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.disconnect()
        return False


class AsyncSSHPool:
    """
    异步SSH连接池
    管理多个SSH连接，支持并发操作
    """

    def __init__(
        self,
        max_workers: int = 10,
        connection_timeout: int = SSHConfig.CONNECT_TIMEOUT,
        command_timeout: int = SSHConfig.COMMAND_TIMEOUT
    ):
        """
        初始化SSH连接池
        :param max_workers: 最大并发连接数
        :param connection_timeout: 连接超时时间
        :param command_timeout: 命令超时时间
        """
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.connection_timeout = connection_timeout
        self.command_timeout = command_timeout
        self._clients: Dict[str, AsyncSSHClient] = {}
        self._lock = asyncio.Lock()

    async def get_client(self, host: str) -> AsyncSSHClient:
        """
        获取指定主机的SSH客户端
        :param host: 目标主机IP
        :return: AsyncSSHClient实例
        """
        async with self._lock:
            if host not in self._clients:
                self._clients[host] = AsyncSSHClient(
                    host,
                    executor=self.executor
                )
            return self._clients[host]

    async def execute_on_host(
        self,
        host: str,
        command: str,
        timeout: int = None
    ) -> Tuple[str, str, int, bool]:
        """
        在指定主机上执行命令
        :param host: 目标主机
        :param command: 要执行的命令
        :param timeout: 超时时间
        :return: (stdout, stderr, exit_code, success) 元组
        """
        client = await self.get_client(host)
        try:
            stdout, stderr, exit_code = await client.execute_command(command, timeout or self.command_timeout)
            return stdout, stderr, exit_code, exit_code == 0
        except Exception as e:
            return "", str(e), -1, False

    async def execute_on_hosts(
        self,
        hosts: List[str],
        command: str,
        timeout: int = None,
        max_concurrency: int = 10
    ) -> Dict[str, Tuple[str, str, int, bool]]:
        """
        在多台主机上并发执行同一命令
        :param hosts: 目标主机列表
        :param command: 要执行的命令
        :param timeout: 超时时间
        :param max_concurrency: 最大并发数
        :return: 结果字典，键为主机IP
        """
        semaphore = asyncio.Semaphore(max_concurrency)

        async def _execute_with_limit(host: str):
            async with semaphore:
                return host, await self.execute_on_host(host, command, timeout)

        tasks = [_execute_with_limit(host) for host in hosts]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        result_dict = {}
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"执行命令时出错: {result}")
            else:
                host, data = result
                result_dict[host] = data

        return result_dict

    async def execute_commands_on_host(
        self,
        host: str,
        commands: List[str],
        timeout: int = None
    ) -> List[Dict[str, Any]]:
        """
        在指定主机上执行多条命令（串行）
        :param host: 目标主机
        :param commands: 命令列表
        :param timeout: 超时时间
        :return: 结果列表
        """
        client = await self.get_client(host)
        return await client.execute_commands(commands, timeout or self.command_timeout)

    async def batch_execute(
        self,
        tasks: List[Tuple[str, str]],
        timeout: int = None,
        max_concurrency: int = 10
    ) -> Dict[str, Any]:
        """
        批量执行命令（不同主机不同命令）
        :param tasks: 任务列表，每个元素为 (host, command) 元组
        :param timeout: 超时时间
        :param max_concurrency: 最大并发数
        :return: 结果字典
        """
        semaphore = asyncio.Semaphore(max_concurrency)

        async def _execute_with_limit(host: str, cmd: str):
            async with semaphore:
                stdout, stderr, exit_code, success = await self.execute_on_host(host, cmd, timeout)
                return {
                    'host': host,
                    'command': cmd,
                    'stdout': stdout,
                    'stderr': stderr,
                    'exit_code': exit_code,
                    'success': success,
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }

        async_tasks = [_execute_with_limit(host, cmd) for host, cmd in tasks]
        results = await asyncio.gather(*async_tasks, return_exceptions=True)

        return {
            'total': len(tasks),
            'successful': sum(1 for r in results if isinstance(r, dict) and r.get('success')),
            'failed': sum(1 for r in results if isinstance(r, dict) and not r.get('success')),
            'results': [r for r in results if isinstance(r, dict)]
        }

    async def close_host(self, host: str) -> None:
        """关闭指定主机的连接"""
        async with self._lock:
            if host in self._clients:
                await self._clients[host].disconnect()
                del self._clients[host]

    async def close_all(self) -> None:
        """关闭所有连接"""
        async with self._lock:
            tasks = [client.disconnect() for client in self._clients.values()]
            await asyncio.gather(*tasks, return_exceptions=True)
            self._clients.clear()

    async def __aenter__(self):
        """异步上下文管理器入口"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.close_all()
        self.executor.shutdown(wait=True)
        return False


# 全局连接池实例
_ssh_pool: Optional[AsyncSSHPool] = None


def get_ssh_pool() -> AsyncSSHPool:
    """获取全局SSH连接池实例"""
    global _ssh_pool
    if _ssh_pool is None:
        _ssh_pool = AsyncSSHPool()
    return _ssh_pool


async def close_ssh_pool() -> None:
    """关闭全局SSH连接池"""
    global _ssh_pool
    if _ssh_pool:
        await _ssh_pool.close_all()
        _ssh_pool = None


@asynccontextmanager
async def ssh_pool_context(max_workers: int = 10):
    """
    SSH连接池上下文管理器
    :param max_workers: 最大并发连接数
    :return: AsyncSSHPool实例

    使用示例:
        async with ssh_pool_context() as pool:
            results = await pool.execute_on_hosts(hosts, command)
    """
    pool = AsyncSSHPool(max_workers=max_workers)
    try:
        yield pool
    finally:
        await pool.close_all()


async def execute_on_multiple_hosts(
    hosts: List[str],
    command: str,
    timeout: int = None,
    max_concurrency: int = 10
) -> Dict[str, Tuple[str, str, int, bool]]:
    """
    便捷函数：在多台主机上执行命令
    :param hosts: 目标主机列表
    :param command: 要执行的命令
    :param timeout: 超时时间
    :param max_concurrency: 最大并发数
    :return: 结果字典
    """
    pool = get_ssh_pool()
    return await pool.execute_on_hosts(hosts, command, timeout, max_concurrency)


async def batch_execute_commands(
    tasks: List[Tuple[str, str]],
    timeout: int = None,
    max_concurrency: int = 10
) -> Dict[str, Any]:
    """
    便捷函数：批量执行命令
    :param tasks: 任务列表，每个元素为 (host, command) 元组
    :param timeout: 超时时间
    :param max_concurrency: 最大并发数
    :return: 结果字典
    """
    pool = get_ssh_pool()
    return await pool.batch_execute(tasks, timeout, max_concurrency)


if __name__ == '__main__':
    # 测试代码
    async def main():
        print("异步SSH客户端池测试")
        print("=" * 50)

        # 测试单主机命令执行
        async with ssh_pool_context(max_workers=5) as pool:
            hosts = SSHConfig.get_all_ips()
            if not hosts:
                print("没有配置SSH主机")
                return

            test_host = hosts[0]
            print(f"测试主机: {test_host}")

            # 测试连接
            client = await pool.get_client(test_host)
            is_connected = await client.test_connection()
            print(f"连接状态: {is_connected}")

            if is_connected:
                # 执行命令
                stdout, stderr, exit_code, success = await pool.execute_on_host(
                    test_host, 'hostname'
                )
                print(f"主机名: {stdout.strip()}")

                # 并发执行命令
                commands = [
                    (test_host, 'uname -r'),
                    (test_host, 'uptime'),
                    (test_host, 'free -h'),
                ]
                results = await pool.batch_execute(commands, max_concurrency=3)
                print(f"批量执行结果: 成功 {results['successful']}/{results['total']}")

    asyncio.run(main())
