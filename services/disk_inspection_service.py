#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Author: Aitachi
# Contact: 44158892@qq.com

"""
硬盘巡检服务 - 异步重构版
使用异步SSH客户端和配置管理，支持并发巡检
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from typing import Dict, List, Any, Optional
import logging

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import InspectionConfig, SSHConfig
from utils.logger import setup_logger
from utils.exceptions import SSHConnectionError, SSHAuthenticationError
from utils.async_ssh_client import AsyncSSHPool, get_ssh_pool

logger = setup_logger(__name__)


class AsyncDiskInspector:
    """异步硬盘巡检器 - 使用异步SSH连接池"""

    def __init__(self):
        """初始化异步硬盘巡检器"""
        self.input_file = str(InspectionConfig.SYSTEM_INSPECTION_OUTPUT)
        self.output_file = str(InspectionConfig.DISK_INSPECTION_OUTPUT)
        self.ssh_pool: Optional[AsyncSSHPool] = None

        # 打印路径信息用于调试
        print(f"输入文件路径: {self.input_file}")
        print(f"输出文件路径: {self.output_file}")
        print(f"输入文件是否存在: {os.path.exists(self.input_file)}")

    async def get_ssh_pool(self) -> AsyncSSHPool:
        """获取或创建SSH连接池"""
        if self.ssh_pool is None:
            self.ssh_pool = get_ssh_pool()
        return self.ssh_pool

    def load_abnormal_ips(self) -> List[str]:
        """加载需要巡检的异常硬盘IP列表"""
        try:
            print(f"尝试读取文件: {self.input_file}")
            if not os.path.exists(self.input_file):
                error_msg = f"系统巡检文件不存在: {self.input_file}"
                logger.warning(error_msg)
                print(error_msg)
                return []

            with open(self.input_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                abnormal_disk_ips = data.get('abnormal_disk_ips', [])
                print(f"从system.json读取到的异常硬盘IP: {abnormal_disk_ips}")
                return abnormal_disk_ips
        except (IOError, json.JSONDecodeError) as e:
            error_msg = f"读取系统巡检文件失败: {e}"
            logger.error(error_msg)
            print(error_msg)
            return []
        except Exception as e:
            error_msg = f"读取系统巡检文件时发生未知错误: {e}"
            logger.error(error_msg)
            print(error_msg)
            return []

    def check_ssh_config(self, ip: str) -> tuple[bool, Optional[str]]:
        """检查SSH配置是否存在"""
        config = SSHConfig.get_config(ip)
        if not config:
            return False, "缺少root权限 无法巡检该IP"
        return True, None

    def parse_disk_usage(self, df_output: str) -> List[Dict[str, Any]]:
        """解析磁盘使用率"""
        partitions = []
        try:
            lines = df_output.strip().split('\n')[1:]
            for line in lines:
                parts = line.split()
                if len(parts) >= 6 and parts[0].startswith('/dev/'):
                    partition = {
                        'filesystem': parts[0],
                        'size': parts[1],
                        'used': parts[2],
                        'available': parts[3],
                        'usage_percent': parts[4],
                        'mount_point': parts[5]
                    }
                    partitions.append(partition)
        except (ValueError, IndexError) as e:
            logger.error(f"解析磁盘使用率失败: {e}")
            return {'error': '解析磁盘使用率失败'}
        return partitions

    def parse_disk_hardware(self, lsblk_output: str) -> List[Dict[str, Any]]:
        """解析磁盘硬件信息"""
        disks = []
        try:
            lines = lsblk_output.strip().split('\n')[1:]
            for line in lines:
                parts = line.split()
                if len(parts) >= 3:
                    disk = {
                        'name': parts[0],
                        'size': parts[1],
                        'type': parts[2],
                        'mount_point': parts[3] if len(parts) > 3 else ''
                    }
                    disks.append(disk)
        except (ValueError, IndexError) as e:
            logger.error(f"解析磁盘硬件信息失败: {e}")
            return {'error': '解析磁盘硬件信息失败'}
        return disks

    def parse_disk_smart(self, smart_output: str) -> Dict[str, Any]:
        """解析SMART信息"""
        smart_info = {}
        try:
            lines = smart_output.strip().split('\n')
            for line in lines:
                if 'Model Family:' in line:
                    smart_info['model_family'] = line.split(':')[1].strip()
                elif 'Device Model:' in line:
                    smart_info['device_model'] = line.split(':')[1].strip()
                elif 'Serial Number:' in line:
                    smart_info['serial_number'] = line.split(':')[1].strip()
                elif 'User Capacity:' in line:
                    smart_info['capacity'] = line.split(':')[1].strip()
                elif 'Rotation Rate:' in line:
                    smart_info['rotation_rate'] = line.split(':')[1].strip()
                elif 'SMART overall-health' in line:
                    smart_info['health_status'] = line.split(':')[1].strip()
        except Exception as e:
            logger.error(f"解析SMART信息失败: {e}")
            smart_info['error'] = '解析SMART信息失败'
        return smart_info

    def analyze_disk_status(self, disk_info: Dict[str, Any]) -> Dict[str, Any]:
        """分析磁盘状态"""
        analysis = {
            'status': '正常',
            'warnings': [],
            'recommendations': [],
            'high_usage_partitions': []
        }

        try:
            if 'disk_usage' in disk_info and isinstance(disk_info['disk_usage'], list):
                for partition in disk_info['disk_usage']:
                    if isinstance(partition, dict) and 'usage_percent' in partition:
                        usage_str = partition['usage_percent'].replace('%', '')
                        try:
                            usage = float(usage_str)
                            if usage > 90:
                                analysis['status'] = '严重'
                                analysis['warnings'].append(f"分区 {partition['mount_point']} 使用率过高: {usage}%")
                                analysis['high_usage_partitions'].append(partition)
                                analysis['recommendations'].append(f"立即清理 {partition['mount_point']} 分区")
                            elif usage > 80:
                                analysis['status'] = '警告'
                                analysis['warnings'].append(f"分区 {partition['mount_point']} 使用率较高: {usage}%")
                                analysis['high_usage_partitions'].append(partition)
                                analysis['recommendations'].append(f"监控 {partition['mount_point']} 分区使用情况")
                        except ValueError:
                            pass

            if 'smart_info' in disk_info and isinstance(disk_info['smart_info'], dict):
                health = disk_info['smart_info'].get('health_status', '')
                if 'PASSED' not in health and health != '':
                    analysis['warnings'].append(f"硬盘健康状态异常: {health}")
                    analysis['recommendations'].append("检查硬盘健康状态，考虑备份数据")

        except Exception as e:
            analysis['error'] = f'分析失败: {str(e)}'

        return analysis

    def create_test_data(self) -> bool:
        """创建测试数据文件，如果system.json不存在"""
        try:
            # 确保data目录存在
            data_dir = os.path.dirname(self.input_file)
            os.makedirs(data_dir, exist_ok=True)

            # 创建测试的system.json文件
            test_data = {
                'generation_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'query_parameters': {
                    'hours': 6,
                    'memory_threshold': 70,
                    'disk_threshold': 80
                },
                'abnormal_memory_ips': ['192.168.10.152', '192.168.121.23'],
                'abnormal_disk_ips': ['192.168.121.23', '192.168.121.26'],
                'server_monitoring': {
                    'abnormal_memory_ips': ['192.168.10.152', '192.168.121.23'],
                    'abnormal_disk_ips': ['192.168.121.23', '192.168.121.26'],
                    'memory_details': [],
                    'disk_details': []
                },
                'environment_monitoring': {
                    'abnormal_environment_details': []
                }
            }

            with open(self.input_file, 'w', encoding='utf-8') as f:
                json.dump(test_data, f, ensure_ascii=False, indent=2)

            print(f"创建测试数据文件: {self.input_file}")
            logger.info(f"创建测试数据文件: {self.input_file}")
            return True
        except Exception as e:
            print(f"创建测试数据文件失败: {e}")
            logger.error(f"创建测试数据文件失败: {e}")
            return False

    async def inspect_single_server(self, ip: str) -> Dict[str, Any]:
        """异步巡检单台服务器"""
        result = {
            'ip': ip,
            'status': '巡检失败',
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'ssh_connection': {},
            'disk_usage': [],
            'hardware_info': [],
            'smart_info': {},
            'large_files': [],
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
            result['ssh_connection'] = {
                'status': '连接成功',
                'user': SSHConfig.get_config(ip).get('username', 'root')
            }

            # 并发执行多个命令
            commands = [
                'df -h',
                'lsblk -o NAME,SIZE,TYPE,MOUNTPOINT',
                'smartctl -a /dev/sda 2>/dev/null || smartctl -a /dev/vda 2>/dev/null || echo "smartctl not available"',
                'find / -type f -size +100M 2>/dev/null | head -10',
                'du -sh /var/log /tmp /var/cache 2>/dev/null || echo "du failed"'
            ]

            tasks = [pool.execute_on_host(ip, cmd) for cmd in commands]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # 处理磁盘使用率
            if isinstance(results[0], tuple) and results[0][3]:
                result['disk_usage'] = self.parse_disk_usage(results[0][0])
                print(f"  ✓ 获取磁盘使用率成功")

            # 处理硬件信息
            if isinstance(results[1], tuple) and results[1][3]:
                result['hardware_info'] = self.parse_disk_hardware(results[1][0])
                print(f"  ✓ 获取硬盘硬件信息成功")

            # 处理SMART信息
            if isinstance(results[2], tuple) and results[2][3]:
                stdout = results[2][0]
                if stdout and 'not available' not in stdout:
                    result['smart_info'] = self.parse_disk_smart(stdout)
                    print(f"  ✓ 获取SMART信息成功")
                else:
                    print(f"  ⚠ SMART信息不可用")

            # 处理大文件
            if isinstance(results[3], tuple) and results[3][3]:
                result['large_files'] = [f for f in results[3][0].strip().split('\n') if f.strip()][:10]
                print(f"  ✓ 找到 {len(result['large_files'])} 个大文件")

            # 处理目录大小
            if isinstance(results[4], tuple) and results[4][3]:
                stdout = results[4][0]
                if stdout and 'failed' not in stdout:
                    result['directory_sizes'] = stdout.strip()
                    print(f"  ✓ 获取目录大小信息成功")

            # 分析磁盘状态
            result['analysis'] = self.analyze_disk_status(result)
            result['status'] = '巡检成功'

            logger.info(f"服务器 {ip} 硬盘巡检完成")

        except Exception as e:
            result['error'] = str(e)
            logger.error(f"服务器 {ip} 硬盘巡检失败: {e}")

        return result

    async def inspect_disk_details(self, ip_list: Optional[List[str]] = None) -> Dict[str, Any]:
        """异步执行硬盘详细巡检（并发）"""
        print("硬盘巡检服务启动（异步模式）")
        logger.info("硬盘巡检服务启动（异步模式）")

        if not ip_list:
            print("从system.json文件读取异常硬盘IP")
            ip_list = self.load_abnormal_ips()

            # 如果没有读取到IP且文件不存在，尝试创建测试数据
            if not ip_list and not os.path.exists(self.input_file):
                print("system.json文件不存在，创建测试数据...")
                if self.create_test_data():
                    ip_list = self.load_abnormal_ips()

        if not ip_list:
            print("没有找到需要巡检的硬盘异常IP")
            logger.warning("没有找到需要巡检的硬盘异常IP")

            # 提供手动测试选项
            available_ips = SSHConfig.get_all_ips()
            print("是否要手动指定IP进行测试？可用的IP配置有:")
            for ip in available_ips:
                print(f"  - {ip}")

            # 使用配置中的第一个IP作为测试
            if available_ips:
                test_ip = available_ips[0]
                print(f"使用 {test_ip} 进行测试巡检...")
                ip_list = [test_ip]
            else:
                return {}

        print(f"发现需要巡检的硬盘异常IP: {ip_list}")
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

        print("硬盘巡检服务执行完毕")
        logger.info("硬盘巡检服务执行完毕")
        return results

    def save_to_file(self, data: Dict[str, Any]) -> bool:
        """保存结果到文件"""
        try:
            os.makedirs(os.path.dirname(self.output_file), exist_ok=True)
            with open(self.output_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"硬盘巡检结果已保存到: {self.output_file}")
            logger.info(f"硬盘巡检结果已保存到: {self.output_file}")
            return True
        except (IOError, OSError) as e:
            print(f"保存结果文件失败: {e}")
            logger.error(f"保存结果文件失败: {e}")
            return False


async def async_disk_inspection(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """异步硬盘巡检服务入口函数"""
    try:
        print("开始执行硬盘巡检（异步）")
        logger.info("开始执行硬盘巡检（异步）")

        ip_list = params.get('ip_list') if params else None
        inspector = AsyncDiskInspector()

        results = await inspector.inspect_disk_details(ip_list)

        if not results:
            return {
                "success": False,
                "message": "硬盘巡检跳过，没有需要巡检的服务器IP",
                "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "output_file": inspector.output_file,
                "successful_count": 0,
                "failed_count": 0,
                "no_permission_count": 0
            }

        report_data = {
            'generation_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'inspected_count': len(results),
            'success_count': sum(1 for r in results.values() if r.get('status') == '巡检成功'),
            'failed_count': sum(1 for r in results.values() if r.get('status') == '巡检失败'),
            'no_permission_count': sum(
                1 for r in results.values() if r.get('ssh_connection', {}).get('status') == '无权限'),
            'results': results
        }

        inspector.save_to_file(report_data)
        successful_count = report_data['success_count']
        no_permission_count = report_data['no_permission_count']
        print(f"硬盘巡检完成，共处理{len(results)}台服务器，成功{successful_count}台，无权限{no_permission_count}台")

        return {
            "success": True,
            "message": f"硬盘巡检完成，共处理{len(results)}台服务器，成功{successful_count}台",
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "output_file": inspector.output_file,
            "successful_count": successful_count,
            "failed_count": len(results) - successful_count,
            "no_permission_count": no_permission_count
        }

    except Exception as e:
        print(f"硬盘巡检服务异常: {e}")
        logger.error(f"硬盘巡检服务异常: {e}")
        return {
            "success": False,
            "message": f"硬盘巡检服务异常: {str(e)}",
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "error": str(e)
        }


def disk_inspection(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """同步包装函数，用于向后兼容"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # 如果已经在事件循环中，创建新任务
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(
                    lambda: asyncio.run(async_disk_inspection(params))
                )
                return future.result()
        else:
            return asyncio.run(async_disk_inspection(params))
    except Exception as e:
        return {
            "success": False,
            "message": f"硬盘巡检失败: {str(e)}",
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "error": str(e)
        }


if __name__ == "__main__":
    # 测试异步执行
    result = asyncio.run(async_disk_inspection())
    print(json.dumps(result, ensure_ascii=False, indent=2))
