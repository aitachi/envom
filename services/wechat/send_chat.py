#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Author: Aitachi
# Contact: 44158892@qq.com

"""
企业微信发送消息服务 - 重构版
使用统一的企业微信客户端
"""

import json
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Union, List, Optional
import logging

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from utils.wechat_client import WeChatClient, get_wechat_client
from config.settings import WeChatConfig
from utils.path_helper import get_project_root
from utils.logger import setup_logger

logger = setup_logger(__name__)


def add_chat_record(
    to_user: Union[str, List[str]],
    content: str,
    corp_id: str,
    agent_id: str,
    msg_type: str = "text"
) -> bool:
    """
    添加聊天记录到chat.json文件
    :param to_user: 接收用户
    :param content: 消息内容
    :param corp_id: 企业ID
    :param agent_id: 应用ID
    :param msg_type: 消息类型
    :return: 是否成功
    """
    try:
        project_root = get_project_root()
        chat_file = project_root / 'chat.json'

        current_time = datetime.now()
        timestamp_unix = int(current_time.timestamp())
        timestamp_formatted = current_time.strftime("%Y-%m-%d %H:%M:%S")

        # 生成消息ID
        msg_id = str(timestamp_unix * 1000 + int(current_time.microsecond / 1000))

        # 处理多用户情况
        if isinstance(to_user, list):
            to_users = to_user
        else:
            to_users = [to_user]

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
        for user in to_users:
            chat_record = {
                "to_user": user,
                "from_user": "system",
                "create_time": str(timestamp_unix),
                "create_time_formatted": timestamp_formatted,
                "msg_type": msg_type,
                "content": content,
                "msg_id": msg_id,
                "agent_id": agent_id,
                "timestamp": timestamp_formatted,
                "timestamp_unix": timestamp_unix
            }
            chat_history.append(chat_record)

        # 保存到文件
        with open(chat_file, 'w', encoding='utf-8') as f:
            json.dump(chat_history, f, ensure_ascii=False, indent=2)

        logger.debug(f"聊天记录已保存到: {chat_file}")
        return True
    except (IOError, OSError) as e:
        logger.error(f"添加聊天记录时发生IO错误: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"添加聊天记录时发生异常: {str(e)}")
        return False


def send_wechat_work_message(
    corp_id: str,
    corp_secret: str,
    agent_id: str,
    to_user: Union[str, List[str]],
    content: str
) -> bool:
    """
    发送企业微信消息
    :param corp_id: 企业ID
    :param corp_secret: 企业密钥
    :param agent_id: 应用ID
    :param to_user: 接收用户
    :param content: 消息内容
    :return: 是否成功
    """
    try:
        logger.info(f"正在发送企业微信消息...")
        logger.info(f"接收用户: {to_user}")

        # 创建企业微信客户端
        client = WeChatClient(corp_id=corp_id, corp_secret=corp_secret, agent_id=agent_id)

        # 发送消息
        result = client.send_text_message(to_user, content)

        if result.get('success'):
            logger.info("消息发送成功")
            # 发送成功后添加聊天记录
            add_chat_record(to_user, content, corp_id, agent_id)
            return True
        else:
            error_msg = result.get('error', '未知错误')
            logger.error(f"消息发送失败: {error_msg}")
            return False

    except Exception as e:
        logger.error(f"发送消息时发生异常: {str(e)}")
        return False


def send_wechat_work_message_simple(
    to_user: Union[str, List[str]],
    content: str
) -> bool:
    """
    使用默认配置发送企业微信消息
    :param to_user: 接收用户
    :param content: 消息内容
    :return: 是否成功
    """
    try:
        client = get_wechat_client()
        result = client.send_text_message(to_user, content)

        if result.get('success'):
            add_chat_record(to_user, content, client.corp_id, client.agent_id)
            return True
        return False

    except Exception as e:
        logger.error(f"发送消息时发生异常: {str(e)}")
        return False


def wechat_notification_service(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    企业微信通知服务
    :param params: 参数字典，包含 to_user, content, corp_id, corp_secret, agent_id
    :return: 结果字典
    """
    if not params:
        return {
            "success": False,
            "message": "参数不能为空",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    to_user = params.get('to_user')
    content = params.get('content')

    if not to_user:
        return {
            "success": False,
            "message": "参数错误：to_user（接收用户）不能为空",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    if not content:
        return {
            "success": False,
            "message": "参数错误：content（消息内容）不能为空",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    # 使用传入的参数或配置中的默认值
    corp_id = params.get('corp_id') or WeChatConfig.CORP_ID
    corp_secret = params.get('corp_secret') or WeChatConfig.CORP_SECRET
    agent_id = params.get('agent_id') or WeChatConfig.AGENT_ID

    # 验证配置
    if not all([corp_id, corp_secret, agent_id]):
        return {
            "success": False,
            "message": "企业微信配置不完整，请设置 WECHAT_CORP_ID, WECHAT_CORP_SECRET, WECHAT_AGENT_ID",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    try:
        success = send_wechat_work_message(corp_id, corp_secret, agent_id, to_user, content)

        if success:
            return {
                "success": True,
                "message": f"企业微信消息发送成功",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "details": {
                    "to_user": to_user,
                    "content_length": len(content),
                    "corp_id": corp_id,
                    "agent_id": agent_id
                }
            }
        else:
            return {
                "success": False,
                "message": "企业微信消息发送失败",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "details": {
                    "to_user": to_user
                }
            }

    except Exception as e:
        logger.error(f"企业微信服务异常：{str(e)}")
        return {
            "success": False,
            "message": f"企业微信服务异常：{str(e)}",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "error": str(e)
        }


if __name__ == "__main__":
    # 测试代码
    logging.basicConfig(level=logging.DEBUG)

    # 使用配置中的默认值
    result = wechat_notification_service({
        'to_user': WeChatConfig.NOTIFY_USERS[0] if WeChatConfig.NOTIFY_USERS else 'test_user',
        'content': '这是一条测试消息'
    })

    print(json.dumps(result, ensure_ascii=False, indent=2))
