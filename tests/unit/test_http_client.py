#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HTTP客户端单元测试
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.http_client import LLMClient, HTTPClientError, TimeoutConfig
from utils.schemas import ChatRequest, ChatResponse


class TestLLMClient:
    """LLM客户端测试"""

    @pytest.fixture
    def client_config(self):
        """客户端配置fixture"""
        return {
            'base_url': 'http://test.example.com',
            'api_key': 'test-key',
            'model': 'test-model'
        }

    @pytest.mark.asyncio
    async def test_client_initialization(self, client_config):
        """测试客户端初始化"""
        async with LLMClient(**client_config) as client:
            assert client.base_url == client_config['base_url']
            assert client.headers.get('Authorization') == f"Bearer {client_config['api_key']}"

    @pytest.mark.asyncio
    async def test_send_chat_request(self, client_config):
        """测试发送聊天请求"""
        mock_response = Mock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            'choices': [{'message': {'content': 'Test response'}}],
            'usage': {'total_tokens': 10}
        })

        with patch('aiohttp.ClientSession.post', return_value=mock_response):
            async with LLMClient(**client_config) as client:
                request = ChatRequest(
                    messages=[{'role': 'user', 'content': 'Hello'}]
                )
                response = await client.chat(request)

                assert response.content == 'Test response'
                assert response.total_tokens == 10

    @pytest.mark.asyncio
    async def test_connection_timeout(self, client_config):
        """测试连接超时"""
        with patch('aiohttp.ClientSession.post', side_effect=asyncio.TimeoutError()):
            async with LLMClient(**client_config, timeout=1) as client:
                request = ChatRequest(
                    messages=[{'role': 'user', 'content': 'Hello'}]
                )
                with pytest.raises(HTTPClientError):
                    await client.chat(request)

    @pytest.mark.asyncio
    async def test_http_error_handling(self, client_config):
        """测试HTTP错误处理"""
        mock_response = Mock()
        mock_response.status = 500
        mock_response.text = AsyncMock(return_value="Internal Server Error")

        with patch('aiohttp.ClientSession.post', return_value=mock_response):
            async with LLMClient(**client_config) as client:
                request = ChatRequest(
                    messages=[{'role': 'user', 'content': 'Hello'}]
                )
                with pytest.raises(HTTPClientError):
                    await client.chat(request)


class TestTimeoutConfig:
    """超时配置测试"""

    def test_http_timeout_values(self):
        """测试HTTP超时配置值"""
        assert TimeoutConfig.HTTP_REQUEST_TIMEOUT == 30
        assert TimeoutConfig.HTTP_LONG_REQUEST_TIMEOUT == 180
        assert TimeoutConfig.HTTP_SHORT_REQUEST_TIMEOUT == 10

    def test_ssh_timeout_values(self):
        """测试SSH超时配置值"""
        assert TimeoutConfig.SSH_CONNECT_TIMEOUT == 15
        assert TimeoutConfig.SSH_COMMAND_TIMEOUT == 30
        assert TimeoutConfig.SSH_LONG_COMMAND_TIMEOUT == 300

    def test_database_timeout_values(self):
        """测试数据库超时配置值"""
        assert TimeoutConfig.DB_CONNECT_TIMEOUT == 10
        assert TimeoutConfig.DB_QUERY_TIMEOUT == 30
        assert TimeoutConfig.DB_TRANSACTION_TIMEOUT == 60


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
