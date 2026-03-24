#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据验证模式单元测试
"""

import pytest
from pydantic import ValidationError

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.schemas import (
    ChatRequest, ChatResponse, Message,
    InspectionRequest, InspectionResult,
    HealthCheckResponse, ComponentHealth
)


class TestMessage:
    """消息模型测试"""

    def test_valid_message(self):
        """测试有效消息创建"""
        message = Message(role='user', content='Hello')
        assert message.role == 'user'
        assert message.content == 'Hello'

    def test_message_with_optional_fields(self):
        """测试带可选字段的消息"""
        message = Message(
            role='assistant',
            content='Response',
            name='Bot',
            function_call=None
        )
        assert message.name == 'Bot'

    def test_invalid_role(self):
        """测试无效角色"""
        with pytest.raises(ValidationError):
            Message(role='invalid', content='Hello')

    def test_empty_content(self):
        """测试空内容"""
        with pytest.raises(ValidationError):
            Message(role='user', content='')


class TestChatRequest:
    """聊天请求模型测试"""

    def test_valid_chat_request(self):
        """测试有效聊天请求"""
        request = ChatRequest(
            messages=[
                Message(role='user', content='Hello')
            ]
        )
        assert len(request.messages) == 1
        assert request.model == 'gpt-3.5-turbo'  # 默认值

    def test_chat_request_with_custom_model(self):
        """测试自定义模型的聊天请求"""
        request = ChatRequest(
            messages=[Message(role='user', content='Hello')],
            model='custom-model',
            temperature=0.8,
            max_tokens=2000
        )
        assert request.model == 'custom-model'
        assert request.temperature == 0.8
        assert request.max_tokens == 2000

    def test_empty_messages(self):
        """测试空消息列表"""
        with pytest.raises(ValidationError):
            ChatRequest(messages=[])


class TestChatResponse:
    """聊天响应模型测试"""

    def test_valid_chat_response(self):
        """测试有效聊天响应"""
        response = ChatResponse(
            content='Response text',
            role='assistant',
            total_tokens=100
        )
        assert response.content == 'Response text'
        assert response.total_tokens == 100

    def test_chat_response_with_all_fields(self):
        """测试带所有字段的聊天响应"""
        response = ChatResponse(
            content='Response',
            role='assistant',
            model='gpt-4',
            prompt_tokens=50,
            completion_tokens=50,
            total_tokens=100,
            finish_reason='stop'
        )
        assert response.model == 'gpt-4'
        assert response.finish_reason == 'stop'


class TestInspectionRequest:
    """巡检请求模型测试"""

    def test_valid_inspection_request(self):
        """测试有效巡检请求"""
        request = InspectionRequest(
            inspection_type='memory',
            ip_list=['192.168.1.1', '192.168.1.2']
        )
        assert request.inspection_type == 'memory'
        assert len(request.ip_list) == 2

    def test_inspection_request_with_thresholds(self):
        """测试带阈值的巡检请求"""
        request = InspectionRequest(
            inspection_type='disk',
            ip_list=['192.168.1.1'],
            memory_threshold=80,
            disk_threshold=85
        )
        assert request.memory_threshold == 80
        assert request.disk_threshold == 85

    def test_invalid_inspection_type(self):
        """测试无效巡检类型"""
        with pytest.raises(ValidationError):
            InspectionRequest(
                inspection_type='invalid_type',
                ip_list=[]
            )


class TestInspectionResult:
    """巡检结果模型测试"""

    def test_successful_inspection_result(self):
        """测试成功的巡检结果"""
        result = InspectionResult(
            success=True,
            message='Inspection completed',
            inspected_count=5,
            successful_count=5,
            failed_count=0
        )
        assert result.success is True
        assert result.successful_count == 5

    def test_failed_inspection_result(self):
        """测试失败的巡检结果"""
        result = InspectionResult(
            success=False,
            message='Inspection failed',
            error='Connection error'
        )
        assert result.success is False
        assert result.error == 'Connection error'


class TestHealthCheckResponse:
    """健康检查响应模型测试"""

    def test_healthy_response(self):
        """测试健康响应"""
        response = HealthCheckResponse(
            status='healthy',
            timestamp='2024-01-01 12:00:00'
        )
        assert response.status == 'healthy'

    def test_response_with_components(self):
        """测试带组件信息的响应"""
        components = {
            'database': ComponentHealth(
                name='database',
                status='healthy',
                message='Database connection OK'
            ),
            'redis': ComponentHealth(
                name='redis',
                status='healthy',
                message='Redis connection OK'
            )
        }

        response = HealthCheckResponse(
            status='healthy',
            timestamp='2024-01-01 12:00:00',
            components=components
        )
        assert len(response.components) == 2
        assert response.components['database'].status == 'healthy'


class TestComponentHealth:
    """组件健康状态模型测试"""

    def test_healthy_component(self):
        """测试健康组件"""
        component = ComponentHealth(
            name='database',
            status='healthy',
            message='Connection OK'
        )
        assert component.name == 'database'
        assert component.status == 'healthy'

    def test_unhealthy_component_with_details(self):
        """测试带详情的不健康组件"""
        component = ComponentHealth(
            name='api',
            status='unhealthy',
            message='API endpoint timeout',
            response_time_ms=5000,
            details={'timeout': True, 'endpoint': '/api/v1/chat'}
        )
        assert component.status == 'unhealthy'
        assert component.response_time_ms == 5000
        assert component.details['timeout'] is True


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
