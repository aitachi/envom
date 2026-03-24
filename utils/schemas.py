#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据验证模型模块
提供统一的数据验证、时间戳处理和空值处理功能
"""
import re
from typing import Optional, List, Dict, Any, Union, Generic, TypeVar
from datetime import datetime
from decimal import Decimal
from enum import Enum

try:
    from pydantic import BaseModel, Field, validator, field_validator
    from pydantic.generics import GenericModel
    PYDANTIC_AVAILABLE = True
except ImportError:
    PYDANTIC_AVAILABLE = False
    # 简单的基类替代（当pydantic不可用时）
    class BaseModel:
        """简化的基类，用于没有pydantic的情况"""

        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)

        def dict(self) -> Dict[str, Any]:
            return self.__dict__

        def model_dump(self) -> Dict[str, Any]:
            return self.dict()

        @classmethod
        def model_validate(cls, obj):
            if isinstance(obj, dict):
                return cls(**obj)
            return obj

from utils.exceptions import ValidationError


# ==================== 时间戳处理 ====================

class TimestampMixin:
    """时间戳处理混入类"""

    @staticmethod
    def current_timestamp() -> float:
        """获取当前Unix时间戳"""
        return datetime.now().timestamp()

    @staticmethod
    def current_datetime_str(format: str = '%Y-%m-%d %H:%M:%S') -> str:
        """获取当前日期时间字符串"""
        return datetime.now().strftime(format)

    @staticmethod
    def timestamp_to_datetime_str(
        timestamp: Union[float, int, str],
        format: str = '%Y-%m-%d %H:%M:%S'
    ) -> str:
        """
        时间戳转日期时间字符串
        :param timestamp: Unix时间戳
        :param format: 输出格式
        :return: 日期时间字符串
        """
        if isinstance(timestamp, str):
            timestamp = float(timestamp)
        return datetime.fromtimestamp(timestamp).strftime(format)

    @staticmethod
    def datetime_str_to_timestamp(
        datetime_str: str,
        format: str = '%Y-%m-%d %H:%M:%S'
    ) -> float:
        """
        日期时间字符串转时间戳
        :param datetime_str: 日期时间字符串
        :param format: 输入格式
        :return: Unix时间戳
        """
        return datetime.strptime(datetime_str, format).timestamp()

    @staticmethod
    def safe_timestamp(value: Any) -> float:
        """
        安全地将各种格式转换为时间戳
        :param value: 输入值（时间戳数字、字符串等）
        :return: Unix时间戳
        """
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            try:
                # 尝试解析为时间戳
                return float(value)
            except ValueError:
                try:
                    # 尝试解析为日期时间字符串
                    return datetime.strptime(
                        value, '%Y-%m-%d %H:%M:%S'
                    ).timestamp()
                except ValueError:
                    pass
        # 默认返回当前时间
        return datetime.now().timestamp()


# ==================== 空值处理 ====================

def normalize_none(value: Any, default: Any = None) -> Any:
    """
    标准化空值处理
    :param value: 输入值
    :param default: 默认值
    :return: 处理后的值
    """
    if value is None:
        return default
    if isinstance(value, str):
        stripped = value.strip()
        if stripped in ('', 'null', 'None', 'N/A', '-'):
            return default
        return stripped
    return value


def safe_float(value: Any, default: float = 0.0) -> float:
    """
    安全地转换为浮点数
    :param value: 输入值
    :param default: 默认值
    :return: 浮点数
    """
    if value is None:
        return default
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_int(value: Any, default: int = 0) -> int:
    """
    安全地转换为整数
    :param value: 输入值
    :param default: 默认值
    :return: 整数
    """
    if value is None:
        return default
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return default


def safe_str(value: Any, default: str = '') -> str:
    """
    安全地转换为字符串
    :param value: 输入值
    :param default: 默认值
    :return: 字符串
    """
    if value is None:
        return default
    return str(value)


def clean_dict(data: Dict[str, Any], remove_empty: bool = True) -> Dict[str, Any]:
    """
    清理字典中的空值
    :param data: 输入字典
    :param remove_empty: 是否移除空字符串
    :return: 清理后的字典
    """
    result = {}
    for key, value in data.items():
        if value is None:
            continue
        if remove_empty and isinstance(value, str) and not value.strip():
            continue
        if isinstance(value, dict):
            result[key] = clean_dict(value, remove_empty)
        elif isinstance(value, list):
            result[key] = [
                clean_dict(item, remove_empty) if isinstance(item, dict) else item
                for item in value if item is not None
            ]
        else:
            result[key] = value
    return result


# ==================== 基础数据模型 ====================

if PYDANTIC_AVAILABLE:
    from pydantic import BaseModel as PydanticBaseModel

    class BaseSchema(PydanticBaseModel, TimestampMixin):
        """基础数据模型"""

        class Config:
            from_attributes = True
            json_encoders = {
                datetime: lambda v: v.strftime('%Y-%m-%d %H:%M:%S'),
                Decimal: lambda v: float(v)
            }

        def to_dict(self) -> Dict[str, Any]:
            """转换为字典"""
            return self.model_dump()

    class PaginationParams(BaseSchema):
        """分页参数"""
        page: int = Field(default=1, ge=1, description="页码")
        page_size: int = Field(default=20, ge=1, le=100, description="每页数量")

        @property
        def offset(self) -> int:
            """计算偏移量"""
            return (self.page - 1) * self.page_size

    class PaginationResponse(BaseSchema, GenericModel, Generic[TypeVar('T')]):
        """分页响应"""
        total: int = Field(description="总数")
        page: int = Field(description="当前页")
        page_size: int = Field(description="每页数量")
        data: List[Any] = Field(default_factory=list, description="数据列表")

        @property
        def total_pages(self) -> int:
            """总页数"""
            return (self.total + self.page_size - 1) // self.page_size

else:
    class BaseSchema(TimestampMixin):
        """简化的基础数据模型（无pydantic时）"""
        pass

    class PaginationParams(BaseSchema):
        """分页参数"""
        def __init__(self, page: int = 1, page_size: int = 20):
            self.page = max(1, page)
            self.page_size = max(1, min(100, page_size))

        @property
        def offset(self) -> int:
            return (self.page - 1) * self.page_size

    class PaginationResponse(BaseSchema):
        """分页响应"""
        def __init__(
            self,
            total: int = 0,
            page: int = 1,
            page_size: int = 20,
            data: List[Any] = None
        ):
            self.total = total
            self.page = page
            self.page_size = page_size
            self.data = data or []

        @property
        def total_pages(self) -> int:
            return (self.total + self.page_size - 1) // self.page_size


# ==================== 服务参数验证 ====================

class InspectionParams(BaseSchema):
    """巡检参数验证"""

    hours: int = Field(default=6, ge=1, le=168, description="查询时间范围（小时）")
    memory_threshold: float = Field(default=70, ge=0, le=100, description="内存阈值（%）")
    disk_threshold: float = Field(default=80, ge=0, le=100, description="磁盘阈值（%）")

    @classmethod
    def validate_params(cls, params: Dict[str, Any]) -> 'InspectionParams':
        """验证并返回规范化参数"""
        if params is None:
            return cls()

        return cls(
            hours=safe_int(params.get('hours'), 6),
            memory_threshold=safe_float(params.get('memory_threshold'), 70),
            disk_threshold=safe_float(params.get('disk_threshold'), 80),
        )


class FullInspectionParams(InspectionParams):
    """完整巡检参数"""

    wait_for_approval: bool = Field(default=False, description="是否等待审批")
    ip_list: Optional[List[str]] = Field(default=None, description="指定IP列表")

    @classmethod
    def validate_params(cls, params: Dict[str, Any]) -> 'FullInspectionParams':
        """验证并返回规范化参数"""
        base_params = super().validate_params(params)

        ip_list = params.get('ip_list') if params else None
        if ip_list and isinstance(ip_list, str):
            ip_list = [ip.strip() for ip in ip_list.split(',') if ip.strip()]

        return cls(
            hours=base_params.hours,
            memory_threshold=base_params.memory_threshold,
            disk_threshold=base_params.disk_threshold,
            wait_for_approval=bool(params.get('wait_for_approval')) if params else False,
            ip_list=ip_list,
        )


# ==================== 服务器信息模型 ====================

class ServerInfo(BaseSchema):
    """服务器信息"""

    ip: str = Field(description="服务器IP地址")
    hostname: Optional[str] = Field(default=None, description="主机名")
    status: str = Field(default="unknown", description="状态")
    cpu_usage: Optional[float] = Field(default=None, description="CPU使用率")
    memory_usage: Optional[float] = Field(default=None, description="内存使用率")
    disk_usage: Optional[float] = Field(default=None, description="磁盘使用率")

    @field_validator('ip')
    @classmethod
    def validate_ip(cls, v: str) -> str:
        """验证IP地址格式"""
        ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
        if not re.match(ip_pattern, v):
            raise ValueError(f'无效的IP地址格式: {v}')
        # 验证每个段在0-255之间
        for segment in v.split('.'):
            if not 0 <= int(segment) <= 255:
                raise ValueError(f'无效的IP地址: {v}')
        return v

    @field_validator('cpu_usage', 'memory_usage', 'disk_usage')
    @classmethod
    def validate_percentage(cls, v: Optional[float]) -> Optional[float]:
        """验证百分比范围"""
        if v is not None:
            if not 0 <= v <= 100:
                raise ValueError(f'百分比必须在0-100之间: {v}')
        return v


class SSHConnectionInfo(BaseSchema):
    """SSH连接信息"""

    host: str = Field(description="主机地址")
    port: int = Field(default=22, ge=1, le=65535, description="端口")
    username: str = Field(default="root", description="用户名")
    status: str = Field(default="disconnected", description="连接状态")
    error: Optional[str] = Field(default=None, description="错误信息")
    connect_time: Optional[float] = Field(default=None, description="连接耗时")


# ==================== 巡检结果模型 ====================

class InspectionResult(BaseSchema):
    """巡检结果基类"""

    success: bool = Field(description="是否成功")
    message: str = Field(description="结果消息")
    timestamp: str = Field(description="时间戳")
    service_name: Optional[str] = Field(default=None, description="服务名称")
    data: Optional[Dict[str, Any]] = Field(default=None, description="结果数据")
    error: Optional[str] = Field(default=None, description="错误信息")

    @classmethod
    def success_result(
        cls,
        message: str,
        data: Dict[str, Any] = None,
        service_name: str = None
    ) -> 'InspectionResult':
        """创建成功结果"""
        return cls(
            success=True,
            message=message,
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            service_name=service_name,
            data=data,
        )

    @classmethod
    def error_result(
        cls,
        error: str,
        service_name: str = None,
        data: Dict[str, Any] = None
    ) -> 'InspectionResult':
        """创建错误结果"""
        return cls(
            success=False,
            message=f"操作失败: {error}",
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            service_name=service_name,
            error=error,
            data=data,
        )


# ==================== 内存升级记录模型 ====================

class MemoryUpgradeRecord(BaseSchema):
    """内存升级记录"""

    memory_id: Optional[str] = Field(default=None, description="内存编号")
    record_id: Optional[str] = Field(default=None, description="记录ID")
    server_ip: str = Field(description="服务器IP")
    time: float = Field(description="创建时间戳")
    datetime: str = Field(description="创建日期时间")
    applied: int = Field(default=0, description="是否已申请")
    solved: int = Field(default=0, description="是否已解决")
    pricing_request: int = Field(default=0, description="价格请求状态")

    current_memory_status: Dict[str, Any] = Field(
        default_factory=dict,
        description="当前内存状态"
    )
    motherboard_info: Dict[str, Any] = Field(
        default_factory=dict,
        description="主板信息"
    )
    recommended_upgrade: Dict[str, Any] = Field(
        default_factory=dict,
        description="推荐升级方案"
    )
    pricing_info: Dict[str, Any] = Field(
        default_factory=lambda: {
            "suggest_price": "",
            "currency": "CNY",
            "suggest_user": "",
            "suggest_time": ""
        },
        description="价格信息"
    )
    upgrade_reasons: List[str] = Field(
        default_factory=list,
        description="升级理由"
    )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemoryUpgradeRecord':
        """从字典创建记录"""
        # 确保时间戳为数字
        if 'time' in data and not isinstance(data['time'], (int, float)):
            data['time'] = safe_timestamp(data['time'])

        # 确保整数字段
        for field in ['applied', 'solved', 'pricing_request']:
            if field in data and not isinstance(data[field], int):
                data[field] = safe_int(data[field])

        # 确保pricing_info存在
        if 'pricing_info' not in data or not data['pricing_info']:
            data['pricing_info'] = {
                "suggest_price": "",
                "currency": "CNY",
                "suggest_user": "",
                "suggest_time": ""
            }

        return cls(**data)


# ==================== 环境监控模型 ====================

class EnvironmentMonitorData(BaseSchema):
    """环境监控数据"""

    type: str = Field(description="类型：温度/湿度/电池")
    value: Union[float, str] = Field(description="数值")
    status: str = Field(description="状态：正常/异常")
    inspection_time: str = Field(description="检测时间")

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EnvironmentMonitorData':
        """从字典创建监控数据"""
        return cls(
            type=data.get('type', ''),
            value=data.get('value', ''),
            status=data.get('status', ''),
            inspection_time=data.get('inspection_time', ''),
        )


# ==================== 硬件分析结果模型 ====================

class HardwareAnalysisResult(BaseSchema):
    """硬件分析结果"""

    memory_details: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="内存详情"
    )
    disk_details: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="硬盘详情"
    )
    successful_servers: Dict[str, Any] = Field(
        default_factory=dict,
        description="成功巡检的服务器"
    )
    failed_servers: Dict[str, Any] = Field(
        default_factory=dict,
        description="失败的服务器"
    )
    no_permission_servers: Dict[str, Any] = Field(
        default_factory=dict,
        description="无权限的服务器"
    )
    environment_monitoring: Dict[str, Any] = Field(
        default_factory=dict,
        description="环境监控"
    )
    monitoring_data: Dict[str, Any] = Field(
        default_factory=dict,
        description="监控数据"
    )


# ==================== 统一响应模型 ====================

class ServiceResponse(BaseSchema):
    """统一服务响应"""

    success: bool = Field(description="是否成功")
    message: str = Field(description="响应消息")
    timestamp: str = Field(description="时间戳")
    data: Optional[Any] = Field(default=None, description="响应数据")
    error: Optional[str] = Field(default=None, description="错误信息")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "操作成功",
                "timestamp": "2025-01-01 12:00:00",
                "data": {},
                "error": None
            }
        }

    @classmethod
    def create(
        cls,
        success: bool,
        message: str,
        data: Any = None,
        error: str = None
    ) -> 'ServiceResponse':
        """创建响应"""
        return cls(
            success=success,
            message=message,
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            data=data,
            error=error,
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'success': self.success,
            'message': self.message,
            'timestamp': self.timestamp,
            'data': self.data,
            'error': self.error,
        }


# ==================== 辅助函数 ====================

def validate_ip_address(ip: str) -> bool:
    """
    验证IP地址格式
    :param ip: IP地址字符串
    :return: 是否有效
    """
    ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
    if not re.match(ip_pattern, ip):
        return False
    for segment in ip.split('.'):
        if not 0 <= int(segment) <= 255:
            return False
    return True


def validate_port(port: int) -> bool:
    """
    验证端口号
    :param port: 端口号
    :return: 是否有效
    """
    return 1 <= port <= 65535


def sanitize_input(text: str, max_length: int = 1000) -> str:
    """
    清理用户输入
    :param text: 输入文本
    :param max_length: 最大长度
    :return: 清理后的文本
    """
    if not text:
        return ''

    # 移除控制字符
    text = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', text)

    # 限制长度
    if len(text) > max_length:
        text = text[:max_length]

    return text.strip()


if __name__ == '__main__':
    # 测试代码
    print("数据验证模型测试")
    print("=" * 50)

    # 测试时间戳处理
    mixin = TimestampMixin()
    ts = mixin.current_timestamp()
    print(f"当前时间戳: {ts}")
    print(f"时间戳转字符串: {mixin.timestamp_to_datetime_str(ts)}")

    # 测试空值处理
    print(f"normalize_none(None): {normalize_none(None, 'default')}")
    print(f"safe_float('123.45'): {safe_float('123.45')}")
    print(f"safe_int('invalid'): {safe_int('invalid', 0)}")

    # 测试IP验证
    print(f"验证IP 192.168.1.1: {validate_ip_address('192.168.1.1')}")
    print(f"验证IP 999.999.999.999: {validate_ip_address('999.999.999.999')}")

    # 测试Pydantic模型（如果可用）
    if PYDANTIC_AVAILABLE:
        print("\nPydantic模型测试:")
        try:
            server = ServerInfo(
                ip="192.168.1.1",
                hostname="test-server",
                cpu_usage=50.5,
            )
            print(f"服务器信息: {server.model_dump()}")
        except Exception as e:
            print(f"模型验证错误: {e}")
    else:
        print("Pydantic不可用，跳过模型测试")
