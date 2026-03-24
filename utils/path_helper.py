#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
路径管理工具
提供统一的路径管理功能，解决 sys.path 混乱问题
"""
import sys
from pathlib import Path
from typing import Union, Optional

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent


def get_project_root() -> Path:
    """
    获取项目根目录
    :return: 项目根目录路径
    """
    return PROJECT_ROOT


def get_config_dir() -> Path:
    """获取配置目录"""
    return PROJECT_ROOT / 'config'


def get_services_dir() -> Path:
    """获取服务目录"""
    return PROJECT_ROOT / 'services'


def get_utils_dir() -> Path:
    """获取工具目录"""
    return PROJECT_ROOT / 'utils'


def get_data_dir() -> Path:
    """获取数据目录"""
    return PROJECT_ROOT / 'data'


def get_logs_dir() -> Path:
    """获取日志目录"""
    return PROJECT_ROOT / 'logs'


def get_services_data_dir() -> Path:
    """获取服务数据目录"""
    return get_services_dir() / 'data'


def resolve_path(relative_path: Union[str, Path], base_dir: Path = None) -> Path:
    """
    解析相对路径为绝对路径
    :param relative_path: 相对路径
    :param base_dir: 基础目录，默认为项目根目录
    :return: 绝对路径
    """
    if base_dir is None:
        base_dir = PROJECT_ROOT

    if isinstance(relative_path, str):
        relative_path = Path(relative_path)

    if relative_path.is_absolute():
        return relative_path

    return (base_dir / relative_path).resolve()


def ensure_dir(directory: Union[str, Path]) -> Path:
    """
    确保目录存在，不存在则创建
    :param directory: 目录路径
    :return: 目录路径
    """
    dir_path = Path(directory)
    dir_path.mkdir(parents=True, exist_ok=True)
    return dir_path


def add_project_to_path() -> None:
    """将项目根目录添加到 sys.path"""
    project_root_str = str(PROJECT_ROOT)
    if project_root_str not in sys.path:
        sys.path.insert(0, project_root_str)


# 自动添加到 sys.path
add_project_to_path()


# 向后兼容的函数
def get_project_root_path() -> str:
    """获取项目根目录路径字符串（向后兼容）"""
    return str(PROJECT_ROOT)


if __name__ == '__main__':
    # 测试代码
    print(f"项目根目录: {get_project_root()}")
    print(f"配置目录: {get_config_dir()}")
    print(f"服务目录: {get_services_dir()}")
    print(f"工具目录: {get_utils_dir()}")
    print(f"数据目录: {get_data_dir()}")
    print(f"日志目录: {get_logs_dir()}")
    print(f"服务数据目录: {get_services_data_dir()}")

    print(f"\n项目根目录在 sys.path 中: {str(PROJECT_ROOT) in sys.path}")
