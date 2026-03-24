#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Author: Aitachi
# Contact: 44158892@qq.com

"""
内存巡检服务 - 异步重构版
使用异步SSH客户端和配置管理，支持并发巡检
"""

import asyncio
import json
import os
import re
import sys
from datetime import datetime
from typing import Dict, List, Any, Optional
import logging

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import InspectionConfig, SSHConfig
from utils.logger import setup_logger
from utils.exceptions import SSHConnectionError, SSHAuthenticationError
from utils.async_ssh_client import AsyncSSHPool, get_ssh_pool, ComponentHealth, HealthStatus
from utils.health import TimeoutConfig

logger = setup_logger(__name__)


class AsyncMemoryInspector:
    """异步内存巡检器 - 使用异步SSH连接池"""

    # 主板型号与内存支持的详细映射表
    MOTHERBOARD_SPECS = {
        # Intel 芯片组 - 消费级
        'H310': {'max_total_memory': 32, 'max_memory_per_slot': 16, 'typical_slots': 2,
                 'memory_types': ['DDR4-2666', 'DDR4-2400', 'DDR4-2133']},
        'B360': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-2666', 'DDR4-2400', 'DDR4-2133']},
        'H370': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-2666', 'DDR4-2400', 'DDR4-2133']},
        'Z370': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-4266', 'DDR4-4000', 'DDR4-3600', 'DDR4-2666']},
        'Z390': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-4266', 'DDR4-4000', 'DDR4-3600', 'DDR4-2666']},
        'B460': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-2933', 'DDR4-2666', 'DDR4-2400']},
        'H470': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-2933', 'DDR4-2666', 'DDR4-2400']},
        'Z490': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-4800', 'DDR4-4266', 'DDR4-3600', 'DDR4-2933']},
        'B560': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2666']},
        'H570': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2666']},
        'Z590': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-5000', 'DDR4-4800', 'DDR4-3600', 'DDR4-3200']},
        'B660': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR5-4800', 'DDR4-3200', 'DDR4-2933']},
        'H670': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR5-4800', 'DDR4-3200', 'DDR4-2933']},
        'Z690': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR5-6400', 'DDR5-5600', 'DDR5-4800', 'DDR4-3200']},
        'B760': {'max_total_memory': 192, 'max_memory_per_slot': 48, 'typical_slots': 4,
                 'memory_types': ['DDR5-5600', 'DDR5-4800', 'DDR4-3200']},
        'H770': {'max_total_memory': 192, 'max_memory_per_slot': 48, 'typical_slots': 4,
                 'memory_types': ['DDR5-5600', 'DDR5-4800', 'DDR4-3200']},
        'Z790': {'max_total_memory': 192, 'max_memory_per_slot': 48, 'typical_slots': 4,
                 'memory_types': ['DDR5-7200', 'DDR5-6400', 'DDR5-5600', 'DDR4-3200']},

        # AMD 芯片组
        'A320': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-2667', 'DDR4-2400', 'DDR4-2133']},
        'B350': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2667']},
        'X370': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-3600', 'DDR4-3200', 'DDR4-2933']},
        'B450': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2667']},
        'X470': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-3600', 'DDR4-3200', 'DDR4-2933']},
        'A520': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2667']},
        'B550': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-4000', 'DDR4-3600', 'DDR4-3200']},
        'X570': {'max_total_memory': 128, 'max_memory_per_slot': 32, 'typical_slots': 4,
                 'memory_types': ['DDR4-4000', 'DDR4-3600', 'DDR4-3200']},
        'B650': {'max_total_memory': 256, 'max_memory_per_slot': 64, 'typical_slots': 4,
                 'memory_types': ['DDR5-5200', 'DDR5-4800', 'DDR5-4000']},
        'X670': {'max_total_memory': 256, 'max_memory_per_slot': 64, 'typical_slots': 4,
                 'memory_types': ['DDR5-6000', 'DDR5-5200', 'DDR5-4800']},

        # 服务器芯片组
        'C621': {'max_total_memory': 2048, 'max_memory_per_slot': 256, 'typical_slots': 8,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2666', 'DDR4-2400']},
        'C622': {'max_total_memory': 2048, 'max_memory_per_slot': 256, 'typical_slots': 8,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2666', 'DDR4-2400']},
        'C624': {'max_total_memory': 2048, 'max_memory_per_slot': 256, 'typical_slots': 12,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2666', 'DDR4-2400']},
        'C627': {'max_total_memory': 2048, 'max_memory_per_slot': 256, 'typical_slots': 12,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2666', 'DDR4-2400']},
        'C629': {'max_total_memory': 2048, 'max_memory_per_slot': 256, 'typical_slots': 12,
                 'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2666', 'DDR4-2400']},
    }

    def __init__(self):
        """初始化异步内存巡检器"""
        self.input_file = str(InspectionConfig.SYSTEM_INSPECTION_OUTPUT)
        self.output_file = str(InspectionConfig.MEMORY_INSPECTION_OUTPUT)
        self.motherboard_specs = self.MOTHERBOARD_SPECS
        self.ssh_pool: Optional[AsyncSSHPool] = None

    async def get_ssh_pool(self) -> AsyncSSHPool:
        """获取或创建SSH连接池"""
        if self.ssh_pool is None:
            self.ssh_pool = get_ssh_pool()
        return self.ssh_pool

    def load_abnormal_ips(self) -> List[str]:
        """加载需要巡检的异常内存IP列表"""
        try:
            if not os.path.exists(self.input_file):
                logger.error(f"系统巡检文件不存在: {self.input_file}")
                return []

            with open(self.input_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('abnormal_memory_ips', [])
        except (IOError, json.JSONDecodeError) as e:
            logger.error(f"读取系统巡检文件失败: {e}")
            return []
        except Exception as e:
            logger.error(f"读取系统巡检文件时发生未知错误: {e}")
            return []

    def check_ssh_config(self, ip: str) -> tuple[bool, Optional[str]]:
        """检查SSH配置是否存在"""
        config = SSHConfig.get_config(ip)
        if not config:
            return False, "缺少root权限 无法巡检该IP"
        return True, None

    def _get_chipset_specs(self, chipset: str) -> Dict[str, Any]:
        """获取芯片组的详细规格"""
        if chipset in self.motherboard_specs:
            return self.motherboard_specs[chipset]

        # 模糊匹配
        for key in self.motherboard_specs.keys():
            if key in chipset or chipset in key:
                return self.motherboard_specs[key]

        # 默认规格
        return {
            'max_total_memory': 128,
            'max_memory_per_slot': 32,
            'typical_slots': 4,
            'memory_types': ['DDR4-3200', 'DDR4-2933', 'DDR4-2666']
        }

    def parse_memory_usage(self, free_output: str) -> Dict[str, Any]:
        """解析内存使用情况"""
        try:
            lines = free_output.strip().split('\n')
            for line in lines:
                if 'Mem:' in line:
                    parts = line.split()
                    if len(parts) >= 4:
                        total_gb = parts[1]
                        used_gb = parts[2]
                        available_gb = parts[3] if len(parts) > 3 else parts[3]

                        # 转换为KB进行计算
                        if 'Gi' in total_gb:
                            total_kb = float(total_gb.replace('Gi', '')) * 1024 * 1024
                            used_kb = float(used_gb.replace('Gi', '')) * 1024 * 1024
                        elif 'Mi' in total_gb:
                            total_kb = float(total_gb.replace('Mi', '')) * 1024
                            used_kb = float(used_gb.replace('Mi', '')) * 1024
                        else:
                            total_kb = float(total_gb)
                            used_kb = float(used_gb)

                        usage_percent = round((used_kb / total_kb) * 100, 2) if total_kb > 0 else 0

                        return {
                            'total_memory': total_gb,
                            'used_memory': used_gb,
                            'available_memory': available_gb,
                            'usage_percent': usage_percent,
                            'total_memory_gb': round(total_kb / (1024 * 1024), 2)
                        }
        except (ValueError, IndexError) as e:
            logger.error(f"解析内存使用率失败: {e}")
            return {'error': '解析内存使用率失败'}
        return {}

    def parse_motherboard_info(self, dmidecode_output: str) -> Dict[str, Any]:
        """解析主板信息和内存规格"""
        motherboard_info = {
            'manufacturer': '未知',
            'product_name': '未知',
            'version': '未知',
            'chipset': '未知',
            'max_total_memory': '未知',
            'max_memory_per_slot': '未知',
            'supported_memory_types': [],
            'recommended_slots': '未知'
        }

        try:
            lines = dmidecode_output.strip().split('\n')
            current_section = None

            for line in lines:
                line = line.strip()

                if 'Base Board Information' in line or 'System Information' in line:
                    current_section = 'motherboard'
                elif 'Handle' in line and 'DMI type' in line:
                    current_section = None

                if current_section == 'motherboard':
                    if 'Manufacturer:' in line:
                        motherboard_info['manufacturer'] = line.split(':', 1)[1].strip()
                    elif 'Product Name:' in line:
                        motherboard_info['product_name'] = line.split(':', 1)[1].strip()
                    elif 'Version:' in line:
                        motherboard_info['version'] = line.split(':', 1)[1].strip()

            # 从产品名称中提取芯片组信息
            product_name = motherboard_info['product_name'].upper()
            detected_chipset = None

            chipset_list = sorted(self.motherboard_specs.keys(), reverse=True)
            for chipset in chipset_list:
                if chipset in product_name:
                    detected_chipset = chipset
                    break

            if detected_chipset:
                motherboard_info['chipset'] = detected_chipset
                specs = self._get_chipset_specs(detected_chipset)
                motherboard_info['max_total_memory'] = f"{specs['max_total_memory']}GB"
                motherboard_info['max_memory_per_slot'] = f"{specs['max_memory_per_slot']}GB"
                motherboard_info['supported_memory_types'] = specs['memory_types']
                motherboard_info['recommended_slots'] = specs['typical_slots']
            else:
                default_specs = self._get_chipset_specs('')
                motherboard_info['max_total_memory'] = f"{default_specs['max_total_memory']}GB (估算)"
                motherboard_info['max_memory_per_slot'] = f"{default_specs['max_memory_per_slot']}GB (估算)"
                motherboard_info['supported_memory_types'] = default_specs['memory_types']
                motherboard_info['recommended_slots'] = default_specs['typical_slots']

        except Exception as e:
            logger.error(f"解析主板信息失败: {e}")
            motherboard_info['error'] = f"解析主板信息失败: {str(e)}"

        return motherboard_info

    def parse_memory_hardware(self, dmidecode_output: str) -> Dict[str, Any]:
        """解析内存硬件信息"""
        memory_slots = []
        current_slot = {}
        total_installed_memory = 0
        actual_slots = 0
        max_slot_capacity = 0

        try:
            lines = dmidecode_output.strip().split('\n')
            in_memory_device = False

            for line in lines:
                line = line.strip()

                if 'Memory Device' in line:
                    if current_slot and current_slot.get('size', '') != 'No Module Installed':
                        memory_slots.append(current_slot.copy())
                    current_slot = {}
                    in_memory_device = True
                    actual_slots += 1
                elif 'Handle' in line and 'DMI type' in line and 'Memory Device' not in line:
                    in_memory_device = False

                if in_memory_device:
                    if 'Size:' in line:
                        size_str = line.split(':')[1].strip()
                        current_slot['size'] = size_str

                        if 'No Module Installed' not in size_str and size_str != 'Unknown':
                            if 'GB' in size_str:
                                try:
                                    size_gb = float(re.findall(r'(\d+)', size_str)[0])
                                    total_installed_memory += size_gb
                                    max_slot_capacity = max(max_slot_capacity, size_gb)
                                except (ValueError, IndexError):
                                    pass

                    elif 'Speed:' in line and 'Unknown' not in line:
                        current_slot['speed'] = line.split(':')[1].strip()
                    elif 'Manufacturer:' in line:
                        current_slot['manufacturer'] = line.split(':')[1].strip()
                    elif 'Part Number:' in line:
                        current_slot['part_number'] = line.split(':')[1].strip()
                    elif 'Type:' in line:
                        current_slot['type'] = line.split(':')[1].strip()
                    elif 'Maximum Voltage:' in line:
                        current_slot['voltage'] = line.split(':')[1].strip()

            # 处理最后一个插槽
            if current_slot and current_slot.get('size', '') != 'No Module Installed':
                memory_slots.append(current_slot.copy())

            installed_count = len(memory_slots)
            empty_slots = actual_slots - installed_count

            return {
                'total_slots': actual_slots,
                'installed_slots': installed_count,
                'empty_slots': empty_slots,
                'total_installed_memory_gb': total_installed_memory,
                'max_installed_slot_capacity_gb': max_slot_capacity,
                'memory_modules': memory_slots
            }
        except Exception as e:
            logger.error(f"解析内存硬件信息失败: {e}")
            return {'error': '解析内存硬件信息失败'}

    def parse_top_processes(self, ps_output: str) -> List[Dict[str, Any]]:
        """解析占用内存最高的进程"""
        processes = []
        try:
            lines = ps_output.strip().split('\n')[1:]
            for line in lines:
                parts = line.split()
                if len(parts) >= 11:
                    process = {
                        'user': parts[0],
                        'pid': parts[1],
                        'cpu_percent': parts[2],
                        'memory_percent': parts[3],
                        'memory_usage': parts[5],
                        'command': ' '.join(parts[10:])[:50]
                    }
                    processes.append(process)
        except Exception as e:
            logger.error(f"解析进程信息失败: {e}")
            return {'error': '解析进程信息失败'}
        return processes

    def generate_memory_recommendations(self, memory_info: Dict[str, Any]) -> List[str]:
        """生成详细的内存推荐建议"""
        recommendations = []

        try:
            motherboard_info = memory_info.get('motherboard_info', {})
            hardware_info = memory_info.get('hardware_info', {})
            memory_usage = memory_info.get('memory_usage', {})

            max_total_str = motherboard_info.get('max_total_memory', '128GB')
            max_slot_str = motherboard_info.get('max_memory_per_slot', '32GB')
            total_slots = hardware_info.get('total_slots', 4)
            empty_slots = hardware_info.get('empty_slots', 0)
            current_memory = hardware_info.get('total_installed_memory_gb', 0)

            max_total_gb = float(re.findall(r'(\d+)', max_total_str)[0]) if re.findall(r'(\d+)', max_total_str) else 128
            max_slot_gb = float(re.findall(r'(\d+)', max_slot_str)[0]) if re.findall(r'(\d+)', max_slot_str) else 32

            usage_percent = memory_usage.get('usage_percent', 0)
            if usage_percent > 85:
                recommendations.append(f"内存使用率高达{usage_percent}%，建议立即升级内存")
            elif usage_percent > 75:
                recommendations.append(f"内存使用率{usage_percent}%，建议考虑增加内存")

            if empty_slots > 0:
                if current_memory > 0:
                    remaining_capacity = max_total_gb - current_memory
                    max_additional_per_slot = min(max_slot_gb, remaining_capacity / empty_slots)

                    recommendations.append(
                        f"有{empty_slots}个空闲插槽，每个插槽最大支持{max_slot_gb}GB内存条"
                    )
                    recommendations.append(
                        f"建议配置: 可增加{empty_slots}条{int(max_additional_per_slot)}GB内存条"
                    )

                    if empty_slots >= 2 and max_additional_per_slot >= 16:
                        recommendations.append(
                            f"推荐配置: {empty_slots}x{int(max_additional_per_slot)}GB = {int(empty_slots * max_additional_per_slot)}GB额外内存"
                        )
                else:
                    recommendations.append(f"所有{total_slots}个插槽均可使用，每插槽最大{max_slot_gb}GB")
            else:
                current_max_slot = hardware_info.get('max_installed_slot_capacity_gb', 0)
                if current_max_slot < max_slot_gb:
                    upgrade_potential = (max_slot_gb - current_max_slot) * total_slots
                    recommendations.append(
                        f"可通过替换现有内存条升级: 当前最大单条{current_max_slot}GB，可升级至{max_slot_gb}GB"
                    )
                    recommendations.append(
                        f"最大可升级至: {total_slots}x{max_slot_gb}GB = {int(total_slots * max_slot_gb)}GB"
                    )
                else:
                    recommendations.append("内存配置已达主板最大支持容量")

            supported_types = motherboard_info.get('supported_memory_types', [])
            if supported_types:
                recommendations.append(f"支持内存类型: {', '.join(supported_types[:3])}")
                if 'DDR5' in supported_types[0]:
                    recommendations.append("建议优先选择DDR5内存以获得更好性能")
                elif 'DDR4' in supported_types[0]:
                    recommendations.append("建议选择DDR4-3200或更高频率内存")

        except Exception as e:
            logger.error(f"生成内存建议失败: {e}")
            recommendations.append("内存建议生成失败")

        return recommendations

    def analyze_memory_status(self, memory_info: Dict[str, Any]) -> Dict[str, Any]:
        """分析内存状态"""
        analysis = {
            'status': '正常',
            'warnings': [],
            'recommendations': []
        }

        try:
            if 'memory_usage' in memory_info and isinstance(memory_info['memory_usage'], dict):
                usage_percent = memory_info['memory_usage'].get('usage_percent')
                if isinstance(usage_percent, (int, float)):
                    if usage_percent > 90:
                        analysis['status'] = '严重'
                        analysis['warnings'].append(f'内存使用率过高: {usage_percent}%')
                    elif usage_percent > 80:
                        analysis['status'] = '警告'
                        analysis['warnings'].append(f'内存使用率较高: {usage_percent}%')

            if 'top_processes' in memory_info and isinstance(memory_info['top_processes'], list):
                for process in memory_info['top_processes'][:3]:
                    if isinstance(process, dict) and 'memory_percent' in process:
                        try:
                            mem_pct = float(process['memory_percent'])
                            if mem_pct > 20:
                                analysis['warnings'].append(
                                    f"进程 {process.get('command', 'Unknown')} 占用内存过高: {mem_pct}%")
                        except (ValueError, TypeError):
                            pass

            analysis['recommendations'] = self.generate_memory_recommendations(memory_info)

        except Exception as e:
            analysis['error'] = f'分析失败: {str(e)}'
            logger.error(f"内存状态分析失败: {e}")

        return analysis

    async def inspect_single_server(self, ip: str) -> Dict[str, Any]:
        """异步巡检单台服务器"""
        result = {
            'ip': ip,
            'status': '巡检失败',
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'ssh_connection': {},
            'memory_usage': {},
            'hardware_info': {},
            'motherboard_info': {},
            'top_processes': [],
            'system_info': {},
            'analysis': {},
            'error': None
        }

        has_config, config_error = self.check_ssh_config(ip)
        if not has_config:
            result['ssh_connection'] = {
                'status': '无权限',
                'error': config_error,
                'user': 'root'
            }
            result['error'] = config_error
            return result

        pool = await self.get_ssh_pool()

        try:
            # 使用异步SSH连接池
            result['ssh_connection'] = {
                'status': '连接成功',
                'user': SSHConfig.get_config(ip).get('username', 'root')
            }

            # 并发执行多个命令
            commands = [
                ('free -h', 'memory_usage'),
                ('dmidecode -t memory', 'hardware_info'),
                ('dmidecode -t baseboard && dmidecode -t system', 'motherboard_info'),
                ('ps aux --sort=-%mem | head -10', 'top_processes'),
                ('cat /proc/meminfo | head -10', 'meminfo'),
                ('uptime', 'uptime')
            ]

            tasks = []
            for cmd, _ in commands:
                tasks.append(pool.execute_on_host(ip, cmd))

            results = await asyncio.gather(*tasks, return_exceptions=True)

            # 处理结果
            if results[0][3]:  # free -h
                result['memory_usage'] = self.parse_memory_usage(results[0][0])
                result['memory_usage']['raw_output'] = results[0][0].strip()

            if results[1][3]:  # dmidecode -t memory
                result['hardware_info'] = self.parse_memory_hardware(results[1][0])

            if results[2][3]:  # dmidecode -t baseboard
                result['motherboard_info'] = self.parse_motherboard_info(results[2][0])

            if results[3][3]:  # ps aux
                result['top_processes'] = self.parse_top_processes(results[3][0])

            result['system_info'] = {}
            if results[4][3]:  # meminfo
                result['system_info']['meminfo'] = results[4][0].strip()
            if results[5][3]:  # uptime
                result['system_info']['uptime'] = results[5][0].strip()

            # 进行综合分析
            result['analysis'] = self.analyze_memory_status(result)
            result['status'] = '巡检成功'

            logger.info(f"服务器 {ip} 内存巡检完成")

        except Exception as e:
            result['error'] = str(e)
            logger.error(f"服务器 {ip} 内存巡检失败: {e}")

        return result

    async def inspect_memory_details(self, ip_list: Optional[List[str]] = None) -> Dict[str, Any]:
        """异步执行内存详细巡检（并发）"""
        print("内存巡检服务启动（异步模式）")
        logger.info("内存巡检服务启动（异步模式）")
        logger.info(f"输入文件路径: {self.input_file}")

        if not ip_list:
            print("从system.json文件读取异常内存IP")
            ip_list = self.load_abnormal_ips()

        if not ip_list:
            print("没有需要巡检的IP地址")
            logger.warning("没有需要巡检的IP地址")
            return {}

        print(f"发现需要巡检的内存异常IP: {ip_list}")
        print(f"开始并发巡检 {len(ip_list)} 台服务器...")

        # 并发巡检所有服务器
        tasks = [self.inspect_single_server(ip) for ip in ip_list]
        results_list = await asyncio.gather(*tasks, return_exceptions=True)

        results = {}
        for i, result in enumerate(results_list):
            if isinstance(result, Exception):
                ip = ip_list[i]
                results[ip] = {
                    'ip': ip,
                    'status': '巡检失败',
                    'error': str(result),
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
            else:
                results[result['ip']] = result

        print("内存巡检服务执行完毕")
        logger.info("内存巡检服务执行完毕")
        return results

    def save_to_file(self, data: Dict[str, Any]) -> bool:
        """保存结果到文件"""
        try:
            os.makedirs(os.path.dirname(self.output_file), exist_ok=True)
            with open(self.output_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"内存巡检结果已保存到: {self.output_file}")
            logger.info(f"内存巡检结果已保存到: {self.output_file}")
            return True
        except (IOError, OSError) as e:
            print(f"保存结果文件失败: {e}")
            logger.error(f"保存结果文件失败: {e}")
            return False


async def async_memory_inspection(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """异步内存巡检服务入口函数"""
    try:
        print("开始执行内存巡检（异步）")
        logger.info("开始执行内存巡检（异步）")

        ip_list = params.get('ip_list') if params else None
        inspector = AsyncMemoryInspector()

        results = await inspector.inspect_memory_details(ip_list)

        if not results:
            return {"success": False, "error": "未找到需要巡检的IP列表"}

        report_data = {
            'generation_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'inspected_count': len(results),
            'success_count': sum(1 for r in results.values() if r.get('status') == '巡检成功'),
            'failed_count': sum(1 for r in results.values() if r.get('status') == '巡检失败'),
            'no_permission_count': sum(
                1 for r in results.values() if r.get('ssh_connection', {}).get('status') == '无权限'),
            'results': results
        }

        if inspector.save_to_file(report_data):
            successful_count = report_data['success_count']
            no_permission_count = report_data['no_permission_count']
            print(f"内存巡检完成，共处理{len(results)}台服务器，成功{successful_count}台，无权限{no_permission_count}台")
            return {
                "success": True,
                "message": f"内存巡检完成，共处理{len(results)}台服务器",
                "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "output_file": inspector.output_file,
                "successful_count": successful_count,
                "failed_count": len(results) - successful_count,
                "no_permission_count": no_permission_count
            }
        else:
            return {"success": False, "error": "保存内存巡检结果失败"}

    except Exception as e:
        print(f"内存巡检服务异常: {e}")
        logger.error(f"内存巡检服务异常: {e}")
        return {"success": False, "error": f"内存巡检服务异常: {str(e)}"}


def memory_inspection(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """同步包装函数，用于向后兼容"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # 如果已经在事件循环中，创建新任务
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(
                    lambda: asyncio.run(async_memory_inspection(params))
                )
                return future.result()
        else:
            return asyncio.run(async_memory_inspection(params))
    except Exception as e:
        return {"success": False, "error": f"内存巡检失败: {str(e)}"}


if __name__ == "__main__":
    # 测试异步执行
    result = asyncio.run(async_memory_inspection())
    print(json.dumps(result, ensure_ascii=False, indent=2))
