#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Author: Aitachi
# Contact: 44158892@qq.com

"""
内存升级申请通知服务 - 重构版
使用统一的企业微信客户端和配置管理
"""

import os
import sys
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
import logging

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.settings import WeChatConfig
from utils.wechat_client import WeChatClient
from utils.path_helper import get_services_data_dir, get_project_root
from utils.logger import setup_logger

logger = setup_logger(__name__)


def load_memory_update_data() -> Optional[Dict[str, Any]]:
    """加载内存更新数据"""
    memory_file = get_services_data_dir() / 'memory_update.json'

    try:
        if memory_file.exists():
            with open(memory_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                logger.info(f"成功加载内存数据，记录数: {len(data) if isinstance(data, list) else 1}")
                return data
        else:
            logger.warning(f"内存数据文件不存在: {memory_file}")
            return None
    except (IOError, OSError) as e:
        logger.error(f"读取内存数据文件失败: {str(e)}")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"JSON文件格式错误: {str(e)}")
        return None


def save_memory_update_data(data: Dict[str, Any]) -> bool:
    """保存内存更新数据"""
    memory_file = get_services_data_dir() / 'memory_update.json'

    try:
        os.makedirs(memory_file.parent, exist_ok=True)

        with open(memory_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"内存数据已保存到: {memory_file}")
        return True

    except (IOError, OSError) as e:
        logger.error(f"保存内存数据文件失败: {str(e)}")
        return False


def generate_purchase_application(item: Dict[str, Any]) -> str:
    """生成采购申请内容"""
    try:
        memory_id = item.get('memory_id', 'Unknown')
        server_ip = item.get('server_ip', 'Unknown')

        # 从 pricing_info 中获取数据
        pricing_info = item.get('pricing_info', {})
        suggest_user = pricing_info.get('suggest_user') or 'llm-aitachi'
        suggest_time = pricing_info.get('suggest_time') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        suggest_price = pricing_info.get('suggest_price') or '待询价'

        # 升级推荐信息
        upgrade_recommendation = item.get('upgrade_recommendation', {})
        upgrade_model = upgrade_recommendation.get('model', '未指定')
        upgrade_specs = upgrade_recommendation.get('specifications', '未指定')
        upgrade_quantity = upgrade_recommendation.get('quantity', 0)
        upgrade_priority = upgrade_recommendation.get('priority', '中')

        # 当前内存信息
        current_memory = item.get('current_memory', {})
        current_capacity = current_memory.get('capacity', '未知')
        usage_percent = current_memory.get('usage_percent', 0)

        # 主板信息
        motherboard = item.get('motherboard', {})
        mb_model = motherboard.get('model', '未知')
        max_memory = motherboard.get('max_memory', '未知')

        # 时间线
        upgrade_timeline = item.get('upgrade_timeline', {})
        procurement_time = upgrade_timeline.get('procurement', '未指定')
        installation_time = upgrade_timeline.get('installation', '未指定')

        # 用户显示名映射
        user_display = {
            'llm-aitachi': '刘浏/llm-aitachi',
            'heiha': '王传/hei',
            'chuqi': '初/chui'
        }.get(suggest_user, suggest_user)

        logger.info(f"开始为申请编号 {memory_id} 生成采购申请...")

        # 生成申请内容
        application_content = f"""📋 内存升级采购申请

🔢 申请编号：{memory_id}
🖥️ 服务器IP：{server_ip}
👤 申请人：{user_display}
📅 申请时间：{suggest_time}
💰 预估价格：¥{suggest_price}

📊 当前内存状态：
• 容量：{current_capacity}
• 使用率：{usage_percent}%
• 主板型号：{mb_model}
• 最大支持：{max_memory}

📈 升级方案：
• 推荐型号：{upgrade_model}
• 规格容量：{upgrade_specs}
• 购买数量：{upgrade_quantity}个
• 优先级：{upgrade_priority}

⏱️ 预计时间：
• 采购周期：{procurement_time}
• 安装时间：{installation_time}

⏰ 申请提交时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"""

        logger.info(f"申请编号 {memory_id} 的采购申请生成完成")
        return application_content

    except Exception as e:
        logger.error(f"生成采购申请时发生异常: {str(e)}")
        return f"生成采购申请失败: {str(e)}"


def add_chat_record(
    to_users: List[str],
    content: str,
    corp_id: str,
    agent_id: str
) -> bool:
    """为每个用户添加聊天记录"""
    try:
        project_root = get_project_root()
        chat_file = project_root / 'chat.json'

        current_time = datetime.now()
        timestamp_unix = int(current_time.timestamp())
        timestamp_formatted = current_time.strftime("%Y-%m-%d %H:%M:%S")

        # 读取现有聊天记录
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
                "agent_id": agent_id,
                "timestamp": timestamp_formatted,
                "timestamp_unix": timestamp_unix
            }

            chat_history.append(chat_record)

        with open(chat_file, 'w', encoding='utf-8') as f:
            json.dump(chat_history, f, ensure_ascii=False, indent=2)

        logger.info(f"聊天记录已保存，为 {len(to_users)} 个用户创建记录")
        return True

    except (IOError, OSError) as e:
        logger.error(f"添加聊天记录时发生异常: {str(e)}")
        return False


def update_applied_status(
    memory_data: Dict[str, Any],
    need_apply_items: List[Dict[str, Any]]
) -> bool:
    """更新申请状态"""
    data_updated = False
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    logger.info(f"开始更新申请状态，待更新项目数: {len(need_apply_items)}")

    if isinstance(memory_data, list):
        for i, item in enumerate(memory_data):
            if not isinstance(item, dict):
                continue

            mem_id = item.get('memory_id', f'MEM_{i}')

            for need_apply_item in need_apply_items:
                if need_apply_item.get('memory_id') == mem_id:
                    logger.info(f"更新记录 {i}: {mem_id} - applied: 0 -> 1")
                    memory_data[i]['applied'] = 1
                    memory_data[i]['appliedtime'] = current_time
                    data_updated = True
                    break

    elif isinstance(memory_data, dict):
        for key, item in memory_data.items():
            if not isinstance(item, dict):
                continue

            mem_id = item.get('memory_id', key)

            for need_apply_item in need_apply_items:
                if need_apply_item.get('memory_id') == mem_id:
                    logger.info(f"更新记录 {key}: {mem_id} - applied: 0 -> 1")
                    memory_data[key]['applied'] = 1
                    memory_data[key]['appliedtime'] = current_time
                    data_updated = True
                    break

    logger.info(f"申请状态更新完成，数据是否更新: {data_updated}")
    return data_updated


def process_apply_data(memory_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """处理申请数据，筛选需要申请的项目"""
    need_apply_items = []

    logger.info(f"开始处理申请数据，数据类型: {type(memory_data)}")

    if isinstance(memory_data, list):
        logger.info(f"处理列表格式数据，共 {len(memory_data)} 条记录")
        for i, item in enumerate(memory_data):
            if not isinstance(item, dict):
                logger.debug(f"跳过非字典项 {i}: {type(item)}")
                continue

            solved = item.get('solved', 0)
            applied = item.get('applied', 0)
            mem_id = item.get('memory_id', item.get('mem_id', f'MEM_{i}'))

            logger.debug(f"记录 {i}: memory_id={mem_id}, solved={solved}, applied={applied}")

            if solved == 1:
                logger.debug(f"记录 {i} 已解决(solved=1)，跳过处理")
                continue

            if applied == 1:
                logger.debug(f"记录 {i} 已申请(applied=1)，跳过处理")
                continue

            if solved == 0 and applied == 0:
                logger.info(f"记录 {i} 需要申请(solved=0, applied=0)，加入申请列表")
                need_apply_items.append(item)

    elif isinstance(memory_data, dict):
        logger.info(f"处理字典格式数据，共 {len(memory_data)} 个键")
        for key, item in memory_data.items():
            if not isinstance(item, dict):
                logger.debug(f"跳过非字典项 {key}: {type(item)}")
                continue

            solved = item.get('solved', 0)
            applied = item.get('applied', 0)
            mem_id = item.get('memory_id', item.get('mem_id', key))

            logger.debug(f"记录 {key}: memory_id={mem_id}, solved={solved}, applied={applied}")

            if solved == 1:
                logger.debug(f"记录 {key} 已解决(solved=1)，跳过处理")
                continue

            if applied == 1:
                logger.debug(f"记录 {key} 已申请(applied=1)，跳过处理")
                continue

            if solved == 0 and applied == 0:
                logger.info(f"记录 {key} 需要申请(solved=0, applied=0)，加入申请列表")
                need_apply_items.append(item)

    logger.info(f"处理完成，发现 {len(need_apply_items)} 个需要申请的问题")
    return need_apply_items


def memory_apply_notification(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """内存升级申请通知服务"""
    try:
        logger.info("开始执行内存升级申请通知服务")

        # 使用配置中的默认值或传入的参数
        to_users = params.get('to_users') if params else None

        # 加载内存数据
        memory_data = load_memory_update_data()
        if memory_data is None:
            return {
                "success": False,
                "message": "无法加载内存数据文件",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

        # 处理申请数据
        need_apply_items = process_apply_data(memory_data)

        if not need_apply_items:
            logger.info("没有发现需要申请的内存问题")
            return {
                "success": True,
                "message": "没有需要申请的内存升级",
                "apply_count": 0,
                "data_updated": False,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

        # 使用配置中的默认通知用户列表
        if not to_users:
            to_users = WeChatConfig.NOTIFY_USERS

        logger.info(f"发现 {len(need_apply_items)} 个需要申请的问题，准备发送通知到 {to_users}")

        # 创建微信客户端
        wechat_client = WeChatClient()

        success_count = 0
        fail_count = 0
        successfully_sent_items = []

        for i, item in enumerate(need_apply_items):
            logger.info(f"处理第 {i + 1}/{len(need_apply_items)} 个申请项目")

            # 生成申请内容
            application_content = generate_purchase_application(item)

            # 发送企业微信消息
            result = wechat_client.send_text_message(to_users, application_content)

            if result.get('success'):
                success_count += 1
                successfully_sent_items.append(item)
                add_chat_record(to_users, application_content, wechat_client.corp_id, wechat_client.agent_id)
                logger.info(f"第 {i + 1} 个申请发送成功，已发送给 {len(to_users)} 个用户")
            else:
                fail_count += 1
                logger.error(f"第 {i + 1} 个申请发送失败")

            # 添加延迟避免频率限制
            if i < len(need_apply_items) - 1:
                logger.debug(f"等待 3 秒后处理下一个申请项目...")
                time.sleep(3)

        # 更新成功发送的项目的申请状态
        if successfully_sent_items:
            logger.info(f"更新 {len(successfully_sent_items)} 个成功发送项目的申请状态")
            data_updated = update_applied_status(memory_data, successfully_sent_items)

            if data_updated:
                logger.info("申请状态已更新，保存到文件")
                save_success = save_memory_update_data(memory_data)
                if save_success:
                    logger.info("数据保存成功")
                else:
                    logger.error("数据保存失败")

        message = f"发现 {len(need_apply_items)} 个需要申请的内存升级，成功发送 {success_count} 个，失败 {fail_count} 个"
        return {
            "success": success_count > 0,
            "message": message,
            "apply_count": len(need_apply_items),
            "success_count": success_count,
            "fail_count": fail_count,
            "data_updated": len(successfully_sent_items) > 0,
            "recipients": to_users,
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
    logging.basicConfig(level=logging.DEBUG)

    print("=" * 60)
    print("内存升级申请通知服务")
    print("=" * 60)
    result = memory_apply_notification()
    print("=" * 60)
    print("执行结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("=" * 60)
