#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SSH客户端单元测试
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, MagicMock
from io import StringIO

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.ssh_client import SSHClient, ssh_connection, test_ssh_connection
from utils.async_ssh_client import (
    AsyncSSHClient,
    AsyncSSHPool,
    ssh_pool_context,
    execute_on_multiple_hosts
)
from utils.exceptions import (
    SSHConnectionError,
    SSHAuthenticationError,
    SSHCommandError,
    SSHConfigNotFoundError
)
from config.settings import SSHConfig


class TestSSHClient:
    """同步SSH客户端测试"""

    @pytest.fixture
    def mock_config(self):
        """模拟SSH配置"""
        return {
            'username': 'testuser',
            'password': 'testpass',
            'port': 22
        }

    def test_client_initialization(self, mock_config):
        """测试客户端初始化"""
        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            client = SSHClient('192.168.1.1')
            assert client.host == '192.168.1.1'
            assert client.config == mock_config
            assert client._connected is False

    def test_client_config_not_found(self):
        """测试配置未找到"""
        with patch.object(SSHConfig, 'get_config', return_value=None):
            with pytest.raises(SSHConfigNotFoundError):
                SSHClient('192.168.1.1')

    @patch('paramiko.SSHClient')
    def test_connection_success(self, mock_ssh_class, mock_config):
        """测试连接成功"""
        mock_ssh = Mock()
        mock_ssh_class.return_value = mock_ssh

        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            client = SSHClient('192.168.1.1')
            client.connect()

            assert client._connected is True
            mock_ssh.connect.assert_called_once()

    @patch('paramiko.SSHClient')
    def test_execute_command(self, mock_ssh_class, mock_config):
        """测试执行命令"""
        mock_ssh = Mock()
        mock_stdout = Mock()
        mock_stdout.read.return_value = b'test output'
        mock_stderr = Mock()
        mock_stderr.read.return_value = b''
        mock_stdout.channel.recv_exit_status.return_value = 0

        mock_ssh.exec_command.return_value = (Mock(), mock_stdout, mock_stderr)
        mock_ssh_class.return_value = mock_ssh

        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            client = SSHClient('192.168.1.1')
            client._connected = True
            client.client = mock_ssh

            stdout, stderr, exit_code = client.execute_command('ls -la')

            assert stdout == 'test output'
            assert exit_code == 0
            mock_ssh.exec_command.assert_called_once()

    def test_context_manager(self, mock_config):
        """测试上下文管理器"""
        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            with patch.object(SSHClient, 'connect'), \
                 patch.object(SSHClient, 'disconnect'):
                with ssh_connection('192.168.1.1') as client:
                    assert client is not None


class TestAsyncSSHClient:
    """异步SSH客户端测试"""

    @pytest.fixture
    def mock_config(self):
        """模拟SSH配置"""
        return {
            'username': 'testuser',
            'password': 'testpass'
        }

    @pytest.mark.asyncio
    async def test_async_client_initialization(self, mock_config):
        """测试异步客户端初始化"""
        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            client = AsyncSSHClient('192.168.1.1')
            assert client.host == '192.168.1.1'
            assert client._connected is False

    @pytest.mark.asyncio
    async def test_connect_and_disconnect(self, mock_config):
        """测试连接和断开"""
        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            client = AsyncSSHClient('192.168.1.1')

            with patch('paramiko.SSHClient') as mock_ssh_class:
                mock_ssh = Mock()
                mock_ssh_class.return_value = mock_ssh

                await client.connect()
                assert client._connected is True

                await client.disconnect()
                assert client._connected is False

    @pytest.mark.asyncio
    async def test_execute_command(self, mock_config):
        """测试执行命令"""
        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            client = AsyncSSHClient('192.168.1.1')
            client._connected = True

            with patch('paramiko.SSHClient') as mock_ssh_class:
                mock_ssh = Mock()
                mock_stdout = Mock()
                mock_stdout.read.return_value = b'test output'
                mock_stdout.channel.recv_exit_status.return_value = 0
                mock_stderr = Mock()
                mock_stderr.read.return_value = b''

                mock_ssh.exec_command.return_value = (Mock(), mock_stdout, mock_stderr)
                mock_ssh_class.return_value = mock_ssh
                client.client = mock_ssh

                stdout, stderr, exit_code = await client.execute_command('ls')

                assert stdout == 'test output'
                assert exit_code == 0

    @pytest.mark.asyncio
    async def test_execute_commands(self, mock_config):
        """测试批量执行命令"""
        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            client = AsyncSSHClient('192.168.1.1')
            client._connected = True

            with patch('paramiko.SSHClient') as mock_ssh_class:
                mock_ssh = Mock()
                mock_stdout = Mock()
                mock_stdout.read.return_value = b'output'
                mock_stdout.channel.recv_exit_status.return_value = 0
                mock_stderr = Mock()
                mock_stderr.read.return_value = b''

                mock_ssh.exec_command.return_value = (Mock(), mock_stdout, mock_stderr)
                mock_ssh_class.return_value = mock_ssh
                client.client = mock_ssh

                commands = ['ls', 'pwd', 'whoami']
                results = await client.execute_commands(commands)

                assert len(results) == 3
                assert all(r['success'] for r in results)

    @pytest.mark.asyncio
    async def test_async_context_manager(self, mock_config):
        """测试异步上下文管理器"""
        with patch.object(SSHConfig, 'get_config', return_value=mock_config):
            with patch('paramiko.SSHClient') as mock_ssh_class:
                mock_ssh = Mock()
                mock_ssh_class.return_value = mock_ssh

                async with AsyncSSHClient('192.168.1.1') as client:
                    assert client is not None
                    assert client._connected is True


class TestAsyncSSHPool:
    """异步SSH连接池测试"""

    @pytest.mark.asyncio
    async def test_pool_get_client(self):
        """测试从池中获取客户端"""
        pool = AsyncSSHPool(max_workers=2)

        with patch.object(SSHConfig, 'get_config', return_value={'username': 'test'}):
            client1 = await pool.get_client('192.168.1.1')
            client2 = await pool.get_client('192.168.1.1')

            # 应该返回同一个客户端
            assert client1 is client2

        await pool.close_all()

    @pytest.mark.asyncio
    async def test_execute_on_host(self):
        """测试在主机上执行命令"""
        pool = AsyncSSHPool(max_workers=2)

        with patch.object(SSHConfig, 'get_config', return_value={'username': 'test'}):
            with patch.object(AsyncSSHClient, 'execute_command', return_value=('output', '', 0, True)):
                stdout, stderr, exit_code, success = await pool.execute_on_host('192.168.1.1', 'ls')

                assert success is True
                assert stdout == 'output'

        await pool.close_all()

    @pytest.mark.asyncio
    async def test_execute_on_hosts_concurrent(self):
        """测试并发在多主机上执行命令"""
        pool = AsyncSSHPool(max_workers=5)
        hosts = ['192.168.1.1', '192.168.1.2', '192.168.1.3']

        with patch.object(SSHConfig, 'get_config', return_value={'username': 'test'}):
            with patch.object(AsyncSSHClient, 'execute_command', return_value=('output', '', 0, True)):
                results = await pool.execute_on_hosts(hosts, 'ls', max_concurrency=2)

                assert len(results) == 3
                assert all(host in results for host in hosts)

        await pool.close_all()

    @pytest.mark.asyncio
    async def test_batch_execute(self):
        """测试批量执行不同命令"""
        pool = AsyncSSHPool(max_workers=5)
        tasks = [
            ('192.168.1.1', 'ls'),
            ('192.168.1.2', 'pwd'),
            ('192.168.1.1', 'whoami')
        ]

        with patch.object(SSHConfig, 'get_config', return_value={'username': 'test'}):
            with patch.object(AsyncSSHClient, 'execute_command', return_value=('output', '', 0, True)):
                results = await pool.batch_execute(tasks, max_concurrency=2)

                assert results['total'] == 3
                assert results['successful'] == 3
                assert results['failed'] == 0

        await pool.close_all()

    @pytest.mark.asyncio
    async def test_close_host(self):
        """测试关闭单个主机连接"""
        pool = AsyncSSHPool(max_workers=2)

        with patch.object(SSHConfig, 'get_config', return_value={'username': 'test'}):
            client = await pool.get_client('192.168.1.1')
            await pool.close_host('192.168.1.1')

            assert '192.168.1.1' not in pool._clients

        await pool.close_all()


class TestUtilityFunctions:
    """工具函数测试"""

    @pytest.mark.asyncio
    async def test_ssh_pool_context(self):
        """测试SSH连接池上下文管理器"""
        with patch.object(SSHConfig, 'get_config', return_value={'username': 'test'}):
            async with ssh_pool_context(max_workers=2) as pool:
                assert pool is not None
                # 应该自动关闭连接

    @pytest.mark.asyncio
    async def test_execute_on_multiple_hosts(self):
        """测试在多主机上执行命令便捷函数"""
        hosts = ['192.168.1.1', '192.168.1.2']

        with patch.object(SSHConfig, 'get_config', return_value={'username': 'test'}):
            with patch.object(AsyncSSHPool, 'execute_on_hosts', return_value={}):
                results = await execute_on_multiple_hosts(hosts, 'ls')
                assert isinstance(results, dict)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
