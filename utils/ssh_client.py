#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SSH客户端公共模块
提供统一的SSH连接和命令执行功能
"""
import paramiko
from contextlib import contextmanager
from typing import Optional, Tuple, List, Dict, Any
from datetime import datetime
import logging

from config.settings import SSHConfig
from utils.exceptions import (
    SSHConnectionError,
    SSHAuthenticationError,
    SSHCommandError,
    SSHConfigNotFoundError,
    SSHTimeoutError
)

logger = logging.getLogger(__name__)


class SSHClient:
    """
    统一的SSH客户端
    支持密码和密钥认证，提供上下文管理器支持
    """

    def __init__(self, host: str, config: Dict[str, str] = None):
        """
        初始化SSH客户端
        :param host: 目标主机IP
        :param config: SSH配置字典，包含 username, password, key_filename 等
        """
        self.host = host
        self.config = config or SSHConfig.get_config(host)
        self.client: Optional[paramiko.SSHClient] = None
        self._connected = False

        if not self.config:
            raise SSHConfigNotFoundError(host)

    def connect(self, timeout: int = None) -> None:
        """
        建立SSH连接
        :param timeout: 连接超时时间（秒）
        :raises SSHConnectionError: 连接失败时抛出
        """
        if self._connected:
            return

        timeout = timeout or SSHConfig.CONNECT_TIMEOUT

        try:
            self.client = paramiko.SSHClient()

            # 设置主机密钥策略
            if SSHConfig.HOST_KEY_POLICY == 'RejectPolicy':
                # 生产环境应该使用已知主机文件
                self.client.set_missing_host_key_policy(paramiko.RejectPolicy())
            else:
                # 开发环境使用自动添加策略
                self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            # 准备连接参数
            connect_kwargs = {
                'hostname': self.host,
                'port': 22,
                'username': self.config.get('username', 'root'),
                'timeout': timeout,
            }

            # 优先使用密钥认证
            key_filename = self.config.get('key_filename')
            if key_filename:
                connect_kwargs['key_filename'] = key_filename
                logger.debug(f"使用密钥文件连接: {key_filename}")
            else:
                password = self.config.get('password')
                if password:
                    connect_kwargs['password'] = password
                    logger.debug(f"使用密码连接: {self.host}")

            # 建立连接
            self.client.connect(**connect_kwargs)
            self._connected = True
            logger.info(f"SSH连接成功: {self.host}")

        except paramiko.AuthenticationException:
            raise SSHAuthenticationError(
                self.host,
                self.config.get('username', 'root')
            )
        except paramiko.SSHException as e:
            raise SSHConnectionError(self.host, self.config.get('username', 'root'), str(e))
        except Exception as e:
            raise SSHConnectionError(self.host, self.config.get('username', 'root'), str(e))

    def disconnect(self) -> None:
        """断开SSH连接"""
        if self.client:
            try:
                self.client.close()
                logger.debug(f"SSH连接已关闭: {self.host}")
            except Exception as e:
                logger.warning(f"关闭SSH连接时出错: {e}")
            finally:
                self.client = None
                self._connected = False

    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self._connected and self.client is not None

    def execute_command(
        self,
        command: str,
        timeout: int = None,
        raise_on_error: bool = False
    ) -> Tuple[Optional[str], Optional[str], int]:
        """
        执行SSH命令
        :param command: 要执行的命令
        :param timeout: 命令超时时间（秒）
        :param raise_on_error: 是否在命令失败时抛出异常
        :return: (stdout, stderr, exit_code) 元组
        """
        timeout = timeout or SSHConfig.COMMAND_TIMEOUT

        if not self.is_connected():
            self.connect()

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

            logger.debug(f"命令执行完成: {command} (退出码: {exit_code})")
            return stdout_str, stderr_str, exit_code

        except paramiko.SSHException as e:
            if 'timeout' in str(e).lower():
                raise SSHTimeoutError(self.host, f"execute_command({command})", timeout)
            raise SSHCommandError(self.host, command, details=str(e))

    def execute_commands(
        self,
        commands: List[str],
        timeout: int = None,
        raise_on_error: bool = False
    ) -> List[Dict[str, Any]]:
        """
        批量执行SSH命令
        :param commands: 命令列表
        :param timeout: 命令超时时间（秒）
        :param raise_on_error: 是否在命令失败时抛出异常
        :return: 结果列表，每个元素包含 command, stdout, stderr, exit_code
        """
        results = []
        for command in commands:
            try:
                stdout, stderr, exit_code = self.execute_command(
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

    def test_connection(self) -> bool:
        """
        测试SSH连接
        :return: 连接成功返回True，否则返回False
        """
        try:
            if not self.is_connected():
                self.connect()
            # 执行简单命令测试
            stdout, _, exit_code = self.execute_command('echo "test"', timeout=5)
            return exit_code == 0 and 'test' in stdout
        except Exception as e:
            logger.warning(f"SSH连接测试失败: {self.host} - {e}")
            return False

    def get_system_info(self) -> Dict[str, Any]:
        """
        获取系统基本信息
        :return: 系统信息字典
        """
        commands = {
            'hostname': 'hostname',
            'uptime': 'uptime',
            'kernel': 'uname -r',
            'os': 'cat /etc/os-release | grep PRETTY_NAME | cut -d= -f2',
            'cpu': 'nproc',
        }

        info = {'host': self.host}
        for key, cmd in commands.items():
            try:
                stdout, _, _ = self.execute_command(cmd, timeout=10)
                info[key] = stdout.strip().strip('"')
            except Exception as e:
                info[key] = f"Error: {e}"

        return info

    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口，确保连接被关闭"""
        self.disconnect()
        return False

    def __del__(self):
        """析构函数，确保连接被关闭"""
        self.disconnect()


@contextmanager
def ssh_connection(host: str, config: Dict[str, str] = None, timeout: int = None):
    """
    SSH连接上下文管理器
    :param host: 目标主机IP
    :param config: SSH配置字典
    :param timeout: 连接超时时间
    :return: SSHClient实例

    使用示例:
        with ssh_connection('192.168.1.1') as ssh:
            stdout, stderr, code = ssh.execute_command('ls -la')
    """
    client = SSHClient(host, config)
    try:
        client.connect(timeout)
        yield client
    finally:
        client.disconnect()


def get_ssh_client(host: str) -> SSHClient:
    """
    获取指定主机的SSH客户端
    :param host: 目标主机IP
    :return: SSHClient实例
    """
    return SSHClient(host)


def test_ssh_connection(host: str) -> Tuple[bool, str]:
    """
    测试指定主机的SSH连接
    :param host: 目标主机IP
    :return: (是否成功, 消息) 元组
    """
    try:
        client = SSHClient(host)
        if client.test_connection():
            return True, f"SSH连接成功: {host}"
        else:
            return False, f"SSH连接测试失败: {host}"
    except SSHConfigNotFoundError:
        return False, f"未找到主机的SSH配置: {host}"
    except SSHAuthenticationError:
        return False, f"SSH认证失败: {host}"
    except SSHConnectionError as e:
        return False, f"SSH连接失败: {host} - {e.message}"
    except Exception as e:
        return False, f"SSH连接异常: {host} - {str(e)}"


def batch_test_ssh_connections(hosts: List[str]) -> Dict[str, Tuple[bool, str]]:
    """
    批量测试多台主机的SSH连接
    :param hosts: 主机IP列表
    :return: 结果字典，键为IP，值为(是否成功, 消息)元组
    """
    results = {}
    for host in hosts:
        results[host] = test_ssh_connection(host)
    return results


if __name__ == '__main__':
    # 测试代码
    import sys

    logging.basicConfig(level=logging.DEBUG)

    if len(sys.argv) > 1:
        host = sys.argv[1]
    else:
        # 测试第一台配置的主机
        hosts = SSHConfig.get_all_ips()
        if not hosts:
            print("没有配置SSH主机")
            sys.exit(1)
        host = hosts[0]

    print(f"测试SSH连接: {host}")

    try:
        with ssh_connection(host) as ssh:
            print(f"连接成功: {host}")

            # 执行命令
            stdout, stderr, code = ssh.execute_command('hostname')
            print(f"主机名: {stdout.strip()}")

            stdout, stderr, code = ssh.execute_command('free -h')
            print(f"内存信息:\n{stdout}")

            # 获取系统信息
            info = ssh.get_system_info()
            print(f"系统信息: {info}")

    except Exception as e:
        print(f"连接失败: {e}")
