#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
请求日志中间件
提供统一的HTTP请求日志记录功能
"""

import time
import json
import logging
from typing import Callable, Awaitable, Any, Dict
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
from datetime import datetime

from utils.logger import setup_logger

logger = setup_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    请求日志中间件
    记录所有HTTP请求的详细信息
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        skip_paths: list = None,
        log_body: bool = False,
        log_headers: bool = False
    ):
        """
        初始化请求日志中间件
        :param app: ASGI应用
        :param skip_paths: 跳过记录的路径列表
        :param log_body: 是否记录请求/响应体
        :param log_headers: 是否记录请求头
        """
        super().__init__(app)
        self.skip_paths = set(skip_paths or ["/health", "/ready", "/live"])
        self.log_body = log_body
        self.log_headers = log_headers

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        处理请求并记录日志
        :param request: HTTP请求
        :param call_next: 下一个中间件或路由处理器
        :return: HTTP响应
        """
        # 跳过健康检查端点
        if request.url.path in self.skip_paths:
            return await call_next(request)

        # 记录请求开始时间
        start_time = time.time()

        # 提取请求信息
        request_info = await self._extract_request_info(request)

        # 记录请求开始
        logger.info(
            f"Request started: {request.method} {request.url.path}",
            extra={"request_info": request_info}
        )

        # 处理请求
        try:
            response = await call_next(request)

            # 计算处理时间
            process_time = time.time() - start_time

            # 提取响应信息
            response_info = self._extract_response_info(response, process_time)

            # 记录请求完成
            self._log_request_completion(request_info, response_info)

            # 添加处理时间头
            response.headers["X-Process-Time"] = str(process_time)

            return response

        except Exception as e:
            # 记录错误
            process_time = time.time() - start_time
            logger.error(
                f"Request failed: {request.method} {request.url.path}",
                extra={
                    "request_info": request_info,
                    "error": str(e),
                    "process_time": process_time
                },
                exc_info=True
            )
            raise

    async def _extract_request_info(self, request: Request) -> Dict[str, Any]:
        """
        提取请求信息
        :param request: HTTP请求
        :return: 请求信息字典
        """
        info = {
            "method": request.method,
            "path": request.url.path,
            "query_params": str(request.query_params),
            "client": request.client.host if request.client else None,
            "user_agent": request.headers.get("user-agent"),
        }

        # 记录请求头（如果启用）
        if self.log_headers:
            info["headers"] = dict(request.headers)

        # 记录请求体（如果启用且是JSON）
        if self.log_body and request.method in ["POST", "PUT", "PATCH"]:
            try:
                body = await request.body()
                if body:
                    content_type = request.headers.get("content-type", "")
                    if "application/json" in content_type:
                        try:
                            info["body"] = json.loads(body.decode())
                        except (json.JSONDecodeError, UnicodeDecodeError):
                            info["body"] = "<binary data>"
            except Exception:
                pass

        return info

    def _extract_response_info(self, response: Response, process_time: float) -> Dict[str, Any]:
        """
        提取响应信息
        :param response: HTTP响应
        :param process_time: 处理时间（秒）
        :return: 响应信息字典
        """
        info = {
            "status_code": response.status_code,
            "process_time": round(process_time, 4),
        }

        # 记录响应体（如果启用且是JSON）
        if self.log_body and hasattr(response, "body"):
            try:
                content_type = response.headers.get("content-type", "")
                if "application/json" in content_type:
                    info["body"] = "<response body>"
            except Exception:
                pass

        return info

    def _log_request_completion(self, request_info: Dict, response_info: Dict):
        """
        记录请求完成
        :param request_info: 请求信息
        :param response_info: 响应信息
        """
        status = response_info["status_code"]
        method = request_info["method"]
        path = request_info["path"]
        process_time = response_info["process_time"]

        # 根据状态码确定日志级别
        if status >= 500:
            log_func = logger.error
            status_text = "ERROR"
        elif status >= 400:
            log_func = logger.warning
            status_text = "WARNING"
        elif status >= 300:
            log_func = logger.info
            status_text = "REDIRECT"
        else:
            log_func = logger.info
            status_text = "SUCCESS"

        log_func(
            f"{status_text}: {method} {path} - {status} - {process_time:.3f}s",
            extra={
                "request_info": request_info,
                "response_info": response_info
            }
        )


class ContextMiddleware(BaseHTTPMiddleware):
    """
    上下文中间件
    为每个请求添加上下文信息
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        添加请求上下文
        :param request: HTTP请求
        :param call_next: 下一个中间件或路由处理器
        :return: HTTP响应
        """
        # 添加请求ID
        request_id = request.headers.get("X-Request-ID", self._generate_request_id())
        request.state.request_id = request_id

        # 添加开始时间
        request.state.start_time = time.time()

        # 处理请求
        response = await call_next(request)

        # 添加响应头
        response.headers["X-Request-ID"] = request_id

        return response

    def _generate_request_id(self) -> str:
        """生成请求ID"""
        return f"{int(time.time() * 1000)}-{id(object())}"


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """
    错误处理中间件
    统一处理应用中的异常
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        处理请求并捕获异常
        :param request: HTTP请求
        :param call_next: 下一个中间件或路由处理器
        :return: HTTP响应
        """
        try:
            return await call_next(request)
        except Exception as e:
            logger.error(
                f"Unhandled exception: {request.method} {request.url.path}",
                exc_info=True,
                extra={
                    "path": request.url.path,
                    "method": request.method,
                    "client": request.client.host if request.client else None,
                }
            )

            from fastapi.responses import JSONResponse

            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "error": "Internal server error",
                    "detail": str(e) if logger.level <= logging.DEBUG else None,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
            )


class SecurityMiddleware(BaseHTTPMiddleware):
    """
    安全中间件
    添加安全相关的HTTP头
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        添加安全头
        :param request: HTTP请求
        :param call_next: 下一个中间件或路由处理器
        :return: HTTP响应
        """
        response = await call_next(request)

        # 添加安全头
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        # 移除服务器信息
        if "Server" in response.headers:
            del response.headers["Server"]

        return response


def setup_middleware(app) -> None:
    """
    为FastAPI应用设置所有中间件
    :param app: FastAPI应用实例
    """
    # 注意：中间件的添加顺序很重要
    # 后添加的中间件先执行

    # 1. 安全中间件（最外层）
    app.add_middleware(SecurityMiddleware)

    # 2. 错误处理中间件
    app.add_middleware(ErrorHandlingMiddleware)

    # 3. 上下文中间件
    app.add_middleware(ContextMiddleware)

    # 4. 请求日志中间件（最内层）
    app.add_middleware(
        RequestLoggingMiddleware,
        skip_paths=["/health", "/ready", "/live"],
        log_body=False,  # 生产环境建议关闭
        log_headers=False  # 生产环境建议关闭
    )


# ==================== 便捷函数 ====================

def get_request_id(request: Request) -> str:
    """
    获取请求ID
    :param request: HTTP请求
    :return: 请求ID
    """
    return getattr(request.state, "request_id", "unknown")


def get_process_time(request: Request) -> float:
    """
    获取请求处理时间
    :param request: HTTP请求
    :return: 处理时间（秒）
    """
    if hasattr(request.state, "start_time"):
        return time.time() - request.state.start_time
    return 0.0


# ==================== 日志格式化 ====================

class RequestFormatter(logging.Formatter):
    """
    请求日志格式化器
    自定义日志格式
    """

    def format(self, record: logging.LogRecord) -> str:
        """
        格式化日志记录
        :param record: 日志记录
        :return: 格式化后的日志字符串
        """
        # 添加请求信息（如果存在）
        if hasattr(record, "request_info"):
            request_info = record.request_info
            record.request_method = request_info.get("method", "-")
            record.request_path = request_info.get("path", "-")
            record.request_client = request_info.get("client", "-")
        else:
            record.request_method = "-"
            record.request_path = "-"
            record.request_client = "-"

        # 添加响应信息（如果存在）
        if hasattr(record, "response_info"):
            response_info = record.response_info
            record.response_status = response_info.get("status_code", "-")
            record.process_time = response_info.get("process_time", "-")
        else:
            record.response_status = "-"
            record.process_time = "-"

        return super().format(record)


def setup_request_logging():
    """
    设置请求日志记录器
    """
    # 创建请求日志记录器
    request_logger = logging.getLogger("request")

    # 创建文件处理器
    from config.settings import LogConfig
    log_file = LogConfig.ACCESS_LOG

    handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=LogConfig.MAX_BYTES,
        backupCount=LogConfig.BACKUP_COUNT,
        encoding='utf-8'
    )

    # 设置格式
    formatter = RequestFormatter(
        '%(asctime)s - %(name)s - %(levelname)s - '
        '%(request_method)s %(request_path)s - '
        '%(response_status)s - %(process_time).3fs - '
        '%(request_client)s - %(message)s'
    )
    handler.setFormatter(formatter)

    request_logger.addHandler(handler)
    request_logger.setLevel(logging.INFO)


if __name__ == '__main__':
    # 测试中间件
    from fastapi import FastAPI
    import uvicorn

    app = FastAPI()
    setup_middleware(app)

    @app.get("/")
    async def root():
        return {"message": "Hello World"}

    @app.get("/error")
    async def error():
        raise ValueError("Test error")

    @app.post("/api/test")
    async def test_post(data: dict):
        return data

    # 运行测试服务器
    uvicorn.run(app, host="127.0.0.1", port=8080, log_level="info")
