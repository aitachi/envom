#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
异步HTTP客户端模块
提供统一的异步HTTP请求功能，支持连接池、重试、超时等
"""
import asyncio
import json
import logging
from typing import Optional, Dict, Any, Union, List
from contextlib import asynccontextmanager
import aiohttp
from datetime import datetime

from config.settings import AnalysisConfig
from utils.exceptions import (
    APIRequestError,
    APITimeoutError,
    APIResponseError,
)

logger = logging.getLogger(__name__)


class AsyncHTTPClient:
    """
    异步HTTP客户端
    基于aiohttp实现，支持连接池、重试、超时等高级功能
    """

    def __init__(
        self,
        base_url: str = None,
        timeout: int = 30,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        connector_limit: int = 100,
        connector_limit_per_host: int = 10,
    ):
        """
        初始化异步HTTP客户端
        :param base_url: 基础URL
        :param timeout: 默认超时时间（秒）
        :param max_retries: 最大重试次数
        :param retry_delay: 重试延迟（秒）
        :param connector_limit: 连接池大小
        :param connector_limit_per_host: 每个主机的连接数限制
        """
        self.base_url = base_url.rstrip('/') if base_url else None
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay

        # 创建连接器
        self._connector = aiohttp.TCPConnector(
            limit=connector_limit,
            limit_per_host=connector_limit_per_host,
            ttl_dns_cache=300,
            use_dns_cache=True,
        )

        # 创建会话（延迟初始化）
        self._session: Optional[aiohttp.ClientSession] = None

    async def get_session(self) -> aiohttp.ClientSession:
        """
        获取或创建HTTP会话
        :return: aiohttp.ClientSession
        """
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self._session = aiohttp.ClientSession(
                connector=self._connector,
                timeout=timeout,
                json_serialize=lambda x: json.dumps(x, ensure_ascii=False),
            )
        return self._session

    async def close(self) -> None:
        """关闭HTTP客户端"""
        if self._session and not self._session.closed:
            await self._session.close()
            # 等待连接器关闭
            await asyncio.sleep(0.25)

    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.get_session()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.close()
        return False

    def _build_url(self, endpoint: str) -> str:
        """构建完整的URL"""
        if self.base_url and not endpoint.startswith('http'):
            return f"{self.base_url}/{endpoint.lstrip('/')}"
        return endpoint

    async def _make_request(
        self,
        method: str,
        url: str,
        headers: Dict[str, str] = None,
        params: Dict[str, Any] = None,
        data: Any = None,
        json_data: Dict[str, Any] = None,
        timeout: int = None,
        retry_count: int = 0,
    ) -> Dict[str, Any]:
        """
        执行HTTP请求
        :param method: HTTP方法
        :param url: 请求URL
        :param headers: 请求头
        :param params: 查询参数
        :param data: 请求体数据
        :param json_data: JSON请求体
        :param timeout: 超时时间
        :param retry_count: 当前重试次数
        :return: 响应数据
        """
        session = await self.get_session()
        full_url = self._build_url(url)
        request_timeout = aiohttp.ClientTimeout(total=timeout or self.timeout)

        request_headers = {'Content-Type': 'application/json'}
        if headers:
            request_headers.update(headers)

        try:
            async with session.request(
                method=method,
                url=full_url,
                headers=request_headers,
                params=params,
                data=data,
                json=json_data,
                timeout=request_timeout,
            ) as response:
                response_text = await response.text()

                # 尝试解析JSON
                try:
                    response_data = await response.json()
                except (json.JSONDecodeError, aiohttp.ContentTypeError):
                    response_data = {'text': response_text}

                # 检查HTTP状态码
                if response.status >= 400:
                    error_msg = (
                        f"HTTP {response.status}: {response.reason}"
                    )
                    if isinstance(response_data, dict):
                        error_msg += f" - {response_data}"
                    raise APIRequestError(full_url, response.status, error_msg)

                return {
                    'status': response.status,
                    'data': response_data,
                    'headers': dict(response.headers),
                    'url': str(response.url),
                }

        except asyncio.TimeoutError:
            if retry_count < self.max_retries:
                logger.warning(
                    f"请求超时，{self.retry_delay}秒后重试 ({retry_count + 1}/{self.max_retries}): {full_url}"
                )
                await asyncio.sleep(self.retry_delay)
                return await self._make_request(
                    method, url, headers, params, data, json_data,
                    timeout, retry_count + 1
                )
            raise APITimeoutError(full_url, timeout or self.timeout)

        except aiohttp.ClientError as e:
            if retry_count < self.max_retries:
                logger.warning(
                    f"请求失败: {e}，{self.retry_delay}秒后重试 ({retry_count + 1}/{self.max_retries}): {full_url}"
                )
                await asyncio.sleep(self.retry_delay)
                return await self._make_request(
                    method, url, headers, params, data, json_data,
                    timeout, retry_count + 1
                )
            raise APIRequestError(full_url, details=str(e))

        except (APIRequestError, APITimeoutError):
            raise
        except Exception as e:
            raise APIRequestError(full_url, details=str(e))

    async def get(
        self,
        endpoint: str,
        params: Dict[str, Any] = None,
        headers: Dict[str, str] = None,
        timeout: int = None,
    ) -> Dict[str, Any]:
        """
        发送GET请求
        :param endpoint: 端点路径
        :param params: 查询参数
        :param headers: 请求头
        :param timeout: 超时时间
        :return: 响应数据
        """
        return await self._make_request(
            'GET', endpoint, headers=headers, params=params, timeout=timeout
        )

    async def post(
        self,
        endpoint: str,
        json_data: Dict[str, Any] = None,
        data: Any = None,
        headers: Dict[str, str] = None,
        timeout: int = None,
    ) -> Dict[str, Any]:
        """
        发送POST请求
        :param endpoint: 端点路径
        :param json_data: JSON请求体
        :param data: 请求体数据
        :param headers: 请求头
        :param timeout: 超时时间
        :return: 响应数据
        """
        return await self._make_request(
            'POST', endpoint, headers=headers, data=data, json_data=json_data, timeout=timeout
        )

    async def put(
        self,
        endpoint: str,
        json_data: Dict[str, Any] = None,
        data: Any = None,
        headers: Dict[str, str] = None,
        timeout: int = None,
    ) -> Dict[str, Any]:
        """发送PUT请求"""
        return await self._make_request(
            'PUT', endpoint, headers=headers, data=data, json_data=json_data, timeout=timeout
        )

    async def delete(
        self,
        endpoint: str,
        params: Dict[str, Any] = None,
        headers: Dict[str, str] = None,
        timeout: int = None,
    ) -> Dict[str, Any]:
        """发送DELETE请求"""
        return await self._make_request(
            'DELETE', endpoint, headers=headers, params=params, timeout=timeout
        )

    async def batch_get(
        self,
        endpoints: List[str],
        headers: Dict[str, str] = None,
        timeout: int = None,
    ) -> List[Dict[str, Any]]:
        """
        批量GET请求（并发执行）
        :param endpoints: 端点路径列表
        :param headers: 请求头
        :param timeout: 超时时间
        :return: 响应数据列表
        """
        tasks = [
            self.get(endpoint, headers=headers, timeout=timeout)
            for endpoint in endpoints
        ]
        return await asyncio.gather(*tasks, return_exceptions=True)

    async def batch_post(
        self,
        requests_data: List[Dict[str, Any]],
        headers: Dict[str, str] = None,
        timeout: int = None,
    ) -> List[Dict[str, Any]]:
        """
        批量POST请求（并发执行）
        :param requests_data: 请求数据列表，每个元素包含 endpoint 和 json_data
        :param headers: 请求头
        :param timeout: 超时时间
        :return: 响应数据列表
        """
        tasks = [
            self.post(
                req['endpoint'],
                json_data=req.get('json_data'),
                data=req.get('data'),
                headers=headers,
                timeout=timeout,
            )
            for req in requests_data
        ]
        return await asyncio.gather(*tasks, return_exceptions=True)


class LLMClient(AsyncHTTPClient):
    """
    LLM/AI分析引擎专用客户端
    提供针对AI模型调用的优化功能
    """

    def __init__(
        self,
        base_url: str = None,
        model_name: str = None,
        chat_endpoint: str = '/v1/chat/completions',
        timeout: int = 180,
        max_retries: int = 5,
    ):
        """
        初始化LLM客户端
        :param base_url: API基础URL
        :param model_name: 模型名称
        :param chat_endpoint: 聊天端点
        :param timeout: 超时时间（秒）- AI响应可能较长
        :param max_retries: 最大重试次数
        """
        # 使用配置文件中的默认值
        if base_url is None:
            base_url = AnalysisConfig.BASE_URL
        if model_name is None:
            model_name = AnalysisConfig.MODEL_NAME

        super().__init__(
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            retry_delay=2.0,
        )

        self.model_name = model_name
        self.chat_endpoint = chat_endpoint

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stream: bool = False,
        **kwargs
    ) -> str:
        """
        调用聊天完成API
        :param messages: 消息列表
        :param system_prompt: 系统提示词
        :param temperature: 温度参数
        :param max_tokens: 最大token数
        :param stream: 是否流式输出
        :param kwargs: 其他参数
        :return: AI响应内容
        """
        # 构建消息列表
        request_messages = []
        if system_prompt:
            request_messages.append({"role": "system", "content": system_prompt})
        request_messages.extend(messages)

        payload = {
            "model": self.model_name,
            "messages": request_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
            **kwargs
        }

        try:
            response = await self.post(
                self.chat_endpoint,
                json_data=payload,
            )

            data = response.get('data', {})

            if 'choices' not in data or not data['choices']:
                raise APIResponseError(self.chat_endpoint, '响应中没有choices字段')

            return data['choices'][0]['message']['content']

        except (KeyError, IndexError) as e:
            error_msg = f"解析AI响应失败: {e}"
            logger.error(f"{error_msg}, 响应数据: {response}")
            raise APIResponseError(self.chat_endpoint, error_msg)

    async def chat_completion_with_retry(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        **kwargs
    ) -> Optional[str]:
        """
        调用聊天完成API，失败时返回None而不是抛出异常
        :param messages: 消息列表
        :param system_prompt: 系统提示词
        :param temperature: 温度参数
        :param max_tokens: 最大token数
        :param kwargs: 其他参数
        :return: AI响应内容，失败返回None
        """
        try:
            return await self.chat_completion(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
        except Exception as e:
            logger.error(f"AI分析调用失败: {e}")
            return None

    async def test_connection(self) -> bool:
        """
        测试与AI服务的连接
        :return: 连接成功返回True
        """
        try:
            response = await self.chat_completion(
                messages=[{"role": "user", "content": "你好"}],
                max_tokens=50,
                timeout=10,
            )
            return response is not None
        except Exception as e:
            logger.error(f"AI服务连接测试失败: {e}")
            return False


# 全局客户端实例（单例模式）
_llm_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """
    获取全局LLM客户端实例
    :return: LLMClient实例
    """
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client


async def close_llm_client() -> None:
    """关闭全局LLM客户端"""
    global _llm_client
    if _llm_client:
        await _llm_client.close()
        _llm_client = None


@asynccontextmanager
async def llm_client_context():
    """
    LLM客户端上下文管理器
    使用示例:
        async with llm_client_context() as client:
            response = await client.chat_completion(messages)
    """
    client = LLMClient()
    try:
        yield client
    finally:
        await client.close()


async def call_ai_analysis(
    prompt: str,
    system_prompt: str = None,
    temperature: float = 0.7,
    max_tokens: int = 2000,
    timeout: int = 180,
    max_retries: int = 5,
) -> Optional[str]:
    """
    便捷函数：调用AI分析
    :param prompt: 用户提示词
    :param system_prompt: 系统提示词
    :param temperature: 温度参数
    :param max_tokens: 最大token数
    :param timeout: 超时时间
    :param max_retries: 最大重试次数
    :return: AI响应内容，失败返回None
    """
    client = LLMClient(timeout=timeout, max_retries=max_retries)
    try:
        return await client.chat_completion_with_retry(
            messages=[{"role": "user", "content": prompt}],
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    finally:
        await client.close()


if __name__ == '__main__':
    # 测试代码
    async def main():
        # 测试基本HTTP请求
        async with AsyncHTTPClient(base_url='https://httpbin.org') as client:
            response = await client.get('/get', params={'test': 'value'})
            print(f"GET响应: {response['status']}")

        # 测试LLM客户端
        async with LLMClient() as client:
            is_connected = await client.test_connection()
            print(f"AI服务连接状态: {is_connected}")

            if is_connected:
                response = await client.chat_completion(
                    messages=[{"role": "user", "content": "你好"}],
                    max_tokens=50,
                )
                print(f"AI响应: {response}")

    asyncio.run(main())
