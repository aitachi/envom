#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Author: Aitachi
# Contact: 44158892@qq.com

"""
内存问题解决通知服务 - 重构版
使用统一配置管理和数据库连接池
"""

import json
import os
import sys
from datetime import datetime
from typing import Dict, Any, List, Optional, Union
from pathlib import Path

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

try:
    from config.settings import get_config
    from utils.database_pool import Database
    from utils.logger import setup_logger
    from utils.path_helper import get_project_root
except ImportError as e:
    print(f"导入模块失败: {e}")
    sys.exit(1)

logger = setup_logger(__name__)


def load_memory_update_data(config) -> Optional[List[Dict[str, Any]]]:
    """
    加载内存更新数据
    :param config: 配置对象
    :return: 内存数据列表，失败返回None
    """
    memory_file = config.data_dir / "memory_update.json"
    logger.debug(f"尝试加载内存数据文件: {memory_file}")
    try:
        with open(memory_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            logger.debug(f"成功加载内存数据，记录数: {len(data) if isinstance(data, list) else 1}")
            return data
    except FileNotFoundError:
        logger.error(f"未找到 {memory_file} 文件")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"JSON文件格式错误: {e}")
        return None
    except (IOError, OSError) as e:
        logger.error(f"读取文件时发生IO错误: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"读取文件时发生错误: {str(e)}")
        return None


def save_memory_update_data(config, data: List[Dict[str, Any]]) -> bool:
    """
    保存内存更新数据
    :param config: 配置对象
    :param data: 要保存的数据
    :return: 是否成功
    """
    memory_file = config.data_dir / "memory_update.json"
    try:
        # 确保目录存在
        memory_file.parent.mkdir(parents=True, exist_ok=True)

        # 保存数据
        with open(memory_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.debug(f"内存数据已保存到: {memory_file}")

        # 验证保存结果
        try:
            with open(memory_file, 'r', encoding='utf-8') as f:
                saved_data = json.load(f)
                logger.debug(f"保存验证成功，记录数: {len(saved_data) if isinstance(saved_data, list) else 1}")
                return True
        except Exception as e:
            logger.error(f"保存验证失败: {str(e)}")
            return False

    except (IOError, OSError) as e:
        logger.error(f"保存文件时发生IO错误: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"保存文件时发生错误: {str(e)}")
        return False


def check_memory_status(db: Database, ip: str) -> Optional[str]:
    """
    查询IP的内存状态
    :param db: 数据库实例
    :param ip: 服务器IP
    :return: 内存状态，失败返回None
    """
    logger.debug(f"查询IP {ip} 的内存状态...")
    try:
        query = "SELECT memory_status FROM howso_server_performance_metrics WHERE ip = %s ORDER BY insert_time DESC LIMIT 1"
        result = db.execute_query(query, (ip,))

        if result:
            status = result[0].get('memory_status') if isinstance(result[0], dict) else result[0][0]
            logger.debug(f"IP {ip} 数据库查询结果: {status}")
            return status
        else:
            logger.debug(f"IP {ip} 在数据库中未找到记录")
            return None
    except Exception as e:
        logger.error(f"查询内存状态时发生异常: {str(e)}")
        return None


def send_wechat_work_message(params: Dict[str, Any], config) -> Dict[str, Any]:
    """
    发送企业微信消息到多个用户
    :param params: 参数字典，包含 to_users, content
    :param config: 配置对象
    :return: 发送结果
    """
    try:
        # 延迟导入，避免循环导入
        from services.wechat.send_chat import wechat_notification_service

        to_users = params.get('to_users', [])
        content = params.get('content', '')

        # 将用户列表转换为微信API要求的格式
        if isinstance(to_users, list):
            to_user_str = "|".join(to_users)
        else:
            to_user_str = to_users

        logger.debug(f"准备发送企业微信消息给用户: {to_user_str}")
        logger.debug(f"消息内容长度: {len(content)} 字符")

        # 使用统一的通知服务
        result = wechat_notification_service({
            'to_user': to_user_str,
            'content': content
        })

        if result.get('success'):
            logger.debug("企业微信消息发送成功")
            return {'success': True, 'message': '发送成功'}
        else:
            logger.error(f"企业微信消息发送失败: {result.get('message')}")
            return {'success': False, 'message': result.get('message', '未知错误')}

    except ImportError as e:
        logger.error(f"导入微信通知模块失败: {e}")
        return {'success': False, 'message': f'导入模块失败: {e}'}
    except Exception as e:
        logger.error(f"发送消息时发生异常: {str(e)}")
        return {'success': False, 'message': str(e)}


def add_chat_record(to_users: List[str], content: str, config) -> bool:
    """
    为每个用户添加聊天记录
    :param to_users: 接收用户列表
    :param content: 消息内容
    :param config: 配置对象
    :return: 是否成功
    """
    try:
        current_time = datetime.now()
        timestamp_unix = int(current_time.timestamp())
        timestamp_formatted = current_time.strftime("%Y-%m-%d %H:%M:%S")

        chat_file = config.project_root / 'chat.json'
        try:
            if chat_file.exists():
                with open(chat_file, 'r', encoding='utf-8') as f:
                    chat_history = json.load(f)
            else:
                chat_history = []
        except (json.JSONDecodeError, IOError):
            chat_history = []

        # 为每个用户创建聊天记录
        for to_user in to_users:
            msg_id = str(timestamp_unix * 1000 + int(current_time.microsecond / 1000))

            chat_record = {
                "to_user": to_user,
                "from_user": "system",
                "create_time": str(timestamp_unix),
                "create_time_formatted": timestamp_formatted,
                "msg_type": "text",
                "content": content,
                "msg_id": msg_id,
                "agent_id": str(config.wechat.agent_id),
                "timestamp": timestamp_formatted,
                "timestamp_unix": timestamp_unix
            }

            chat_history.append(chat_record)

        with open(chat_file, 'w', encoding='utf-8') as f:
            json.dump(chat_history, f, ensure_ascii=False, indent=2)

        logger.debug(f"聊天记录已保存，为 {len(to_users)} 个用户创建记录")
        return True
    except (IOError, OSError) as e:
        logger.error(f"添加聊天记录时发生IO错误: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"添加聊天记录时发生异常: {str(e)}")
        return False


def generate_detailed_message(item: Dict[str, Any]) -> str:
    """
    生成详细的恢复通知消息
    :param item: 内存记录
    :return: 格式化的消息
    """
    try:
        mem_id = item.get('memory_id', 'Unknown')
        ip = item.get('server_ip', item.get('ip', 'Unknown'))

        # 获取内存详细信息
        current_memory = item.get('current_memory_status', {})
        pricing_info = item.get('pricing_info', {})
        recommended_upgrade = item.get('recommended_upgrade', {})

        # 基础信息
        total_capacity = current_memory.get('total_capacity_display', '未知')
        used_memory = current_memory.get('used_memory', '未知')
        usage_percentage = current_memory.get('usage_percentage', 0)

        # 升级建议信息
        suggest_price = pricing_info.get('suggest_price', '未知') if isinstance(pricing_info, dict) else '未知'
        memory_model = recommended_upgrade.get('memory_model', '未知') if isinstance(recommended_upgrade, dict) else '未知'
        total_after_upgrade = recommended_upgrade.get('total_capacity_after_upgrade_gb', '未知') if isinstance(recommended_upgrade, dict) else '未知'

        # 构建详细消息
        message = f"""{mem_id}(IP:{ip})内存异常已恢复正常

历史异常情况：
- 总内存容量：{total_capacity}
- 已用内存：{used_memory}
- 使用率：{usage_percentage}%

升级建议信息：
- 推荐内存：{memory_model}
- 升级后容量：{total_after_upgrade}GB
- 预估价格：{suggest_price}

当前状态：内存使用率已恢复正常范围，系统运行稳定"""

        return message

    except Exception as e:
        logger.error(f"生成详细消息时发生异常: {str(e)}")
        # 如果生成详细消息失败，返回简单消息
        mem_id = item.get('memory_id', 'Unknown')
        ip = item.get('server_ip', item.get('ip', 'Unknown'))
        return f"{mem_id}(IP:{ip})内存异常已恢复正常"


def update_solved_status(memory_data: List[Dict[str, Any]], resolved_items: List[Dict[str, Any]]) -> bool:
    """
    更新解决状态
    :param memory_data: 内存数据列表
    :param resolved_items: 已解决的项目列表
    :return: 是否有更新
    """
    data_updated = False
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    logger.debug(f"开始更新解决状态，待更新项目数: {len(resolved_items)}")

    if isinstance(memory_data, list):
        for i, item in enumerate(memory_data):
            if not isinstance(item, dict):
                continue

            mem_id = item.get('memory_id', f'MEM_{i}')

            # 检查是否是需要更新的项目
            for resolved_item in resolved_items:
                if resolved_item.get('memory_id') == mem_id:
                    logger.debug(f"更新记录 {i}: {mem_id} - solved: 0 -> 1")
                    memory_data[i]['solved'] = 1
                    memory_data[i]['solvedtime'] = current_time
                    data_updated = True
                    break

    elif isinstance(memory_data, dict):
        for key, item in memory_data.items():
            if not isinstance(item, dict):
                continue

            mem_id = item.get('memory_id', key)

            # 检查是否是需要更新的项目
            for resolved_item in resolved_items:
                if resolved_item.get('memory_id') == mem_id:
                    logger.debug(f"更新记录 {key}: {mem_id} - solved: 0 -> 1")
                    memory_data[key]['solved'] = 1
                    memory_data[key]['solvedtime'] = current_time
                    data_updated = True
                    break

    logger.debug(f"解决状态更新完成，数据是否更新: {data_updated}")
    return data_updated


def process_memory_data(db: Database, memory_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    处理内存数据
    :param db: 数据库实例
    :param memory_data: 内存数据列表
    :return: 已解决的项目列表
    """
    resolved_items = []

    logger.debug(f"开始处理内存数据，数据类型: {type(memory_data)}")

    if isinstance(memory_data, list):
        logger.debug(f"处理列表格式数据，共 {len(memory_data)} 条记录")
        for i, item in enumerate(memory_data):
            if not isinstance(item, dict):
                logger.debug(f"跳过非字典项 {i}: {type(item)}")
                continue

            solved = item.get('solved', 0)
            mem_id = item.get('memory_id', item.get('mem_id', f'MEM_{i}'))
            ip = item.get('server_ip', item.get('ip', '192.168.10.152'))

            logger.debug(f"记录 {i}: memory_id={mem_id}, ip={ip}, solved={solved}")

            # 如果已经解决，跳过
            if solved == 1:
                logger.debug(f"记录 {i} 已解决(solved=1)，跳过处理")
                continue

            # 如果未解决，检查当前状态
            if solved == 0:
                logger.debug(f"记录 {i} 未解决(solved=0)，检查当前状态...")
                memory_status = check_memory_status(db, ip)

                logger.debug(f"记录 {i} 数据库状态查询结果: {memory_status}")

                if memory_status == '正常':
                    logger.debug(f"记录 {i} 状态已恢复正常，加入解决列表")
                    resolved_items.append(item)
                elif memory_status == '异常':
                    logger.debug(f"记录 {i} 状态仍然异常，保持solved=0")
                else:
                    logger.debug(f"记录 {i} 状态未知({memory_status})，保持solved=0")

    elif isinstance(memory_data, dict):
        logger.debug(f"处理字典格式数据，共 {len(memory_data)} 个键")
        for key, item in memory_data.items():
            if not isinstance(item, dict):
                logger.debug(f"跳过非字典项 {key}: {type(item)}")
                continue

            solved = item.get('solved', 0)
            mem_id = item.get('memory_id', item.get('mem_id', key))
            ip = item.get('server_ip', item.get('ip', '192.168.10.152'))

            logger.debug(f"记录 {key}: memory_id={mem_id}, ip={ip}, solved={solved}")

            # 如果已经解决，跳过
            if solved == 1:
                logger.debug(f"记录 {key} 已解决(solved=1)，跳过处理")
                continue

            # 如果未解决，检查当前状态
            if solved == 0:
                logger.debug(f"记录 {key} 未解决(solved=0)，检查当前状态...")
                memory_status = check_memory_status(db, ip)

                logger.debug(f"记录 {key} 数据库状态查询结果: {memory_status}")

                if memory_status == '正常':
                    logger.debug(f"记录 {key} 状态已恢复正常，加入解决列表")
                    resolved_items.append(item)
                elif memory_status == '异常':
                    logger.debug(f"记录 {key} 状态仍然异常，保持solved=0")
                else:
                    logger.debug(f"记录 {key} 状态未知({memory_status})，保持solved=0")
    else:
        logger.error(f"不支持的数据格式: {type(memory_data)}")

    logger.debug(f"处理完成，发现 {len(resolved_items)} 个已恢复的问题")
    return resolved_items


def memory_resolved_notification(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    内存问题解决通知服务
    :param params: 参数字典（可选）
    :return: 结果字典
    """
    try:
        logger.info("开始执行内存问题解决通知服务")

        # 获取配置
        config = get_config()

        # 从配置获取微信用户，如果没有配置则使用默认值
        TO_USERS = config.wechat.default_users or ["llm-aitachi", "chi"]

        # 加载内存数据
        memory_data = load_memory_update_data(config)
        if memory_data is None:
            return {
                "success": False,
                "message": "无法加载内存数据文件",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

        # 打印当前数据状态用于调试
        logger.debug("当前数据状态:")
        if isinstance(memory_data, list):
            for i, item in enumerate(memory_data):
                if isinstance(item, dict):
                    solved = item.get('solved', 0)
                    mem_id = item.get('memory_id', f'MEM_{i}')
                    ip = item.get('server_ip', 'Unknown')
                    logger.debug(f"  记录 {i}: {mem_id} (IP:{ip}) - solved={solved}")

        # 使用数据库连接池查询状态
        db = Database()

        # 处理内存数据
        resolved_items = process_memory_data(db, memory_data)

        # 如果有已解决的项目，发送通知并更新状态
        if resolved_items:
            logger.info(f"发现 {len(resolved_items)} 个已解决的问题，准备发送通知")

            if len(resolved_items) == 1:
                # 单个问题，生成详细消息
                message = generate_detailed_message(resolved_items[0])
            else:
                # 多个问题，生成汇总消息
                mem_summaries = []
                for item in resolved_items:
                    mem_id = item.get('memory_id', 'Unknown')
                    ip = item.get('server_ip', item.get('ip', 'Unknown'))
                    mem_summaries.append(f"{mem_id}(IP:{ip})")

                message = f"""批量内存问题恢复通知

以下内存问题已恢复正常：
{chr(10).join(['- ' + summary for summary in mem_summaries])}

共计 {len(resolved_items)} 个服务器内存状态已恢复正常，系统运行稳定。"""

            logger.info(f"准备发送的消息:\n{message}")

            # 发送企业微信消息到多个用户
            send_result = send_wechat_work_message({
                'to_users': TO_USERS,
                'content': message
            }, config)

            if send_result.get('success'):
                # 为每个用户添加聊天记录
                add_chat_record(TO_USERS, message, config)

                # 更新解决状态
                logger.info(f"更新 {len(resolved_items)} 个已解决项目的状态")
                data_updated = update_solved_status(memory_data, resolved_items)

                if data_updated:
                    logger.info("解决状态已更新，保存到文件")
                    save_success = save_memory_update_data(config, memory_data)
                    if save_success:
                        logger.info("数据保存成功")
                    else:
                        logger.error("数据保存失败")

                return {
                    "success": True,
                    "message": f"检测到 {len(resolved_items)} 个已解决的内存问题，通知已发送给 {len(TO_USERS)} 个用户",
                    "resolved_count": len(resolved_items),
                    "notification_content": message,
                    "data_updated": data_updated,
                    "recipients": TO_USERS,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
            else:
                return {
                    "success": False,
                    "message": "通知发送失败",
                    "resolved_count": len(resolved_items),
                    "data_updated": False,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
        else:
            logger.info("没有发现已解决的内存问题")
            return {
                "success": True,
                "message": "没有需要通知的已解决内存问题",
                "resolved_count": 0,
                "data_updated": False,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

    except Exception as e:
        logger.error(f"服务执行异常: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "message": f"服务执行异常: {str(e)}",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }


if __name__ == "__main__":
    print("=" * 60)
    print("内存问题解决通知服务")
    print("=" * 60)
    result = memory_resolved_notification()
    print("=" * 60)
    print("执行结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("=" * 60)
