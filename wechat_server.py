# -*- coding: utf-8 -*-
# Author: Aitachi
# Contact: 44158892@qq.com
"""
企业微信消息加解密处理工具 - 重构版
实现完整的SHA1签名验证
"""
import base64
import hashlib
import struct
import time
import os
import json
from typing import Optional, Dict, Any
from datetime import datetime
from flask import Flask, request, jsonify
import xml.etree.ElementTree as ET
import logging

from config.settings import WeChatConfig, PROJECT_ROOT
from utils.logger import setup_logger

logger = setup_logger(__name__)


class WorkWeixinCrypt:
    """
    企业微信消息加解密类
    实现完整的签名验证和消息加解密
    """

    def __init__(
        self,
        token: str = None,
        encoding_aes_key: str = None,
        corp_id: str = None
    ):
        """
        初始化
        :param token: 企业微信设置的Token
        :param encoding_aes_key: 企业微信设置的EncodingAESKey
        :param corp_id: 企业微信的CorpID
        """
        self.token = token or WeChatConfig.TOKEN
        self.corp_id = corp_id or WeChatConfig.CORP_ID

        # 解码AES密钥
        key = encoding_aes_key or WeChatConfig.ENCODING_AES_KEY
        if key:
            self.encoding_aes_key = base64.b64decode(key + "=")
            self.iv = self.encoding_aes_key[:16]
        else:
            self.encoding_aes_key = None
            self.iv = None
            logger.warning("EncodingAESKey未配置，将无法解密消息")

    def verify_signature(
        self,
        msg_signature: str,
        timestamp: str,
        nonce: str,
        echostr: str = None,
        encrypted_msg: str = None
    ) -> bool:
        """
        验证企业微信签名
        :param msg_signature: 签名
        :param timestamp: 时间戳
        :param nonce: 随机字符串
        :param echostr: 回显字符串 (URL验证时使用)
        :param encrypted_msg: 加密消息 (消息接收时使用)
        :return: 签名是否有效
        """
        if not self.token:
            logger.warning("Token未配置，跳过签名验证")
            return True

        # 按字典序排序参数
        data = [self.token, timestamp, nonce]
        if echostr:
            data.append(echostr)
        elif encrypted_msg:
            data.append(encrypted_msg)

        data.sort()
        data_str = ''.join(data)

        # 计算SHA1签名
        signature = hashlib.sha1(data_str.encode('utf-8')).hexdigest()

        is_valid = signature == msg_signature

        if not is_valid:
            logger.warning(
                f"签名验证失败:\n"
                f"  计算: {signature}\n"
                f"  期望: {msg_signature}\n"
                f"  数据: {data_str[:50]}..."
            )

        return is_valid

    def decrypt_message(self, encrypted_msg: str) -> Optional[str]:
        """
        解密企业微信消息
        :param encrypted_msg: 加密的消息字符串
        :return: 解密后的XML字符串
        """
        if not encrypted_msg:
            logger.error("加密消息为空")
            return None

        if not self.encoding_aes_key:
            logger.error("EncodingAESKey未配置，无法解密消息")
            return None

        try:
            from Crypto.Cipher import AES

            # Base64解码
            ciphertext = base64.b64decode(encrypted_msg)

            # AES解密
            cipher = AES.new(self.encoding_aes_key, AES.MODE_CBC, self.iv)
            decrypted = cipher.decrypt(ciphertext)

            # 去除补位
            pad = decrypted[-1]
            if isinstance(pad, str):
                pad = ord(pad)
            plaintext = decrypted[:-pad] if pad > 0 and pad <= 32 else decrypted

            # 验证消息长度
            if len(plaintext) < 16:
                logger.error("解密后的消息长度不足")
                return None

            # 提取消息内容 (跳过16字节随机字符串)
            content = plaintext[16:]
            xml_len = struct.unpack(">I", content[:4])[0]
            xml_content = content[4:4 + xml_len]
            from_corp_id = content[4 + xml_len:]

            # 验证企业ID
            received_corp_id = from_corp_id.decode('utf-8')
            if received_corp_id != self.corp_id:
                logger.error(
                    f"CorpID不匹配:\n"
                    f"  期望: {self.corp_id}\n"
                    f"  实际: {received_corp_id}"
                )
                return None

            logger.info("消息解密成功")
            return xml_content.decode('utf-8')

        except Exception as e:
            logger.error(f"解密消息失败: {str(e)}")
            return None

    def verify_url(
        self,
        msg_signature: str,
        timestamp: str,
        nonce: str,
        echostr: str
    ) -> Optional[str]:
        """
        验证URL有效性（用于首次配置）
        :return: 成功返回解密后的echostr，失败返回None
        """
        # 验证签名
        if not self.verify_signature(msg_signature, timestamp, nonce, echostr=echostr):
            logger.error("URL验证签名校验失败")
            return None

        # 解密echostr
        decrypted_echostr = self.decrypt_message(echostr)

        if decrypted_echostr:
            logger.info("URL验证成功")
        else:
            logger.error("URL验证失败：echostr解密失败")

        return decrypted_echostr


# Flask 应用
app = Flask(__name__)

# 初始化加解密工具
crypt = WorkWeixinCrypt()

# 用于消息去重的集合
_processed_msg_ids = set()


def save_to_file(filename: str, content: str) -> None:
    """将内容保存到文件"""
    try:
        from utils.path_helper import get_logs_dir
        logs_dir = get_logs_dir()

        with open(logs_dir / filename, 'a', encoding='utf-8') as f:
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            f.write(f"\n\n===== {timestamp} =====\n")
            f.write(content)
    except IOError as e:
        logger.error(f"保存文件失败: {str(e)}")


def save_to_chat_json(chat_data: Dict[str, Any]) -> bool:
    """将聊天记录保存到chat.json文件"""
    try:
        chat_file = PROJECT_ROOT / 'chat.json'

        # 读取现有数据
        if chat_file.exists():
            with open(chat_file, 'r', encoding='utf-8') as f:
                try:
                    existing_data = json.load(f)
                except json.JSONDecodeError:
                    existing_data = []
        else:
            existing_data = []

        # 添加新的聊天记录
        existing_data.append(chat_data)

        # 写入文件
        with open(chat_file, 'w', encoding='utf-8') as f:
            json.dump(existing_data, f, ensure_ascii=False, indent=2)

        logger.info(f"聊天记录已保存到 {chat_file}")
        return True

    except (IOError, OSError) as e:
        logger.error(f"保存聊天记录到chat.json失败: {str(e)}")
        save_to_file('error.log', f"保存聊天记录失败: {str(e)}")
        return False


@app.route('/envom/maintain', methods=['GET', 'POST'])
def callback():
    """企业微信回调接口"""
    if request.method == 'GET':
        # URL验证
        msg_signature = request.args.get('msg_signature', '')
        timestamp = request.args.get('timestamp', '')
        nonce = request.args.get('nonce', '')
        echostr = request.args.get('echostr', '')

        # 记录请求信息
        request_info = (
            f"GET 请求参数:\n"
            f"msg_signature: {msg_signature}\n"
            f"timestamp: {timestamp}\n"
            f"nonce: {nonce}\n"
            f"echostr: {echostr[:50]}..." if echostr else "echostr: (空)"
        )
        save_to_file('request.log', request_info)

        logger.info("收到企业微信URL验证请求")

        # 验证URL并返回echostr
        decrypted_echostr = crypt.verify_url(msg_signature, timestamp, nonce, echostr)

        if decrypted_echostr:
            save_to_file('decrypted.log', f"解密后的echostr:\n{decrypted_echostr[:100]}...")
            return decrypted_echostr
        else:
            save_to_file('error.log', "URL验证失败")
            return "Verification failed", 403

    elif request.method == 'POST':
        # 处理消息
        encrypted_msg = request.data.decode('utf-8')

        # 记录请求信息
        request_info = f"POST 请求数据:\n{encrypted_msg[:200]}..."
        save_to_file('request.log', request_info)

        try:
            root = ET.fromstring(encrypted_msg)

            # 提取参数
            msg_signature = root.find('MsgSignature').text if root.find('MsgSignature') is not None else ''
            timestamp = root.find('TimeStamp').text if root.find('TimeStamp') is not None else ''
            nonce = root.find('Nonce').text if root.find('Nonce') is not None else ''
            encrypt_element = root.find('Encrypt')

            if encrypt_element is None:
                logger.error("未找到Encrypt元素")
                save_to_file('error.log', "未找到Encrypt元素")
                return "Invalid message format", 400

            encrypt_data = encrypt_element.text

            # 验证签名
            if not crypt.verify_signature(msg_signature, timestamp, nonce, encrypted_msg=encrypt_data):
                logger.error("消息签名验证失败")
                save_to_file('error.log', "消息签名验证失败")
                return "Signature verification failed", 403

            save_to_file('request.log', f"加密消息:\n{encrypt_data[:100]}...")

            # 解密消息
            decrypted_xml = crypt.decrypt_message(encrypt_data)

            if decrypted_xml:
                save_to_file('decrypted.log', f"解密后的XML:\n{decrypted_xml[:200]}...")

                # 解析XML
                xml_root = ET.fromstring(decrypted_xml)

                to_user = xml_root.find('ToUserName').text if xml_root.find('ToUserName') is not None else ''
                from_user = xml_root.find('FromUserName').text if xml_root.find('FromUserName') is not None else ''
                create_time = xml_root.find('CreateTime').text if xml_root.find('CreateTime') is not None else ''
                msg_type = xml_root.find('MsgType').text if xml_root.find('MsgType') is not None else ''
                content = xml_root.find('Content').text if xml_root.find('Content') is not None else ''
                msg_id = xml_root.find('MsgId').text if xml_root.find('MsgId') is not None else ''
                agent_id = xml_root.find('AgentID').text if xml_root.find('AgentID') is not None else ''

                # 检查消息去重
                if msg_id and msg_id in _processed_msg_ids:
                    logger.info(f"重复消息，已忽略: {msg_id}")
                    return "success"
                elif msg_id:
                    _processed_msg_ids.add(msg_id)
                    # 限制去重集合大小
                    if len(_processed_msg_ids) > 10000:
                        _processed_msg_ids.clear()

                # 格式化时间戳
                if create_time:
                    try:
                        timestamp_unix = int(create_time)
                        timestamp_formatted = datetime.fromtimestamp(timestamp_unix).strftime('%Y-%m-%d %H:%M:%S')
                    except (ValueError, OSError):
                        timestamp_unix = int(time.time())
                        timestamp_formatted = datetime.fromtimestamp(timestamp_unix).strftime('%Y-%m-%d %H:%M:%S')
                else:
                    timestamp_unix = int(time.time())
                    timestamp_formatted = datetime.fromtimestamp(timestamp_unix).strftime('%Y-%m-%d %H:%M:%S')

                # 构建聊天记录数据
                chat_data = {
                    "to_user": to_user,
                    "from_user": from_user,
                    "create_time": str(timestamp_unix),
                    "create_time_formatted": timestamp_formatted,
                    "msg_type": msg_type,
                    "content": content,
                    "msg_id": msg_id,
                    "agent_id": agent_id,
                    "timestamp": timestamp_formatted,
                    "timestamp_unix": timestamp_unix
                }

                # 保存到chat.json
                save_to_chat_json(chat_data)

                # 记录处理成功的日志
                logger.info(f"已处理消息: 来自 {from_user} 的 {msg_type} 类型消息")

            else:
                save_to_file('decrypted.log', "消息解密失败")

        except ET.ParseError as e:
            error_msg = f"解析XML失败: {str(e)}"
            logger.error(error_msg)
            save_to_file('error.log', error_msg)
        except Exception as e:
            error_msg = f"处理POST请求时发生错误: {str(e)}"
            logger.error(error_msg)
            save_to_file('error.log', error_msg)

        return "success"


@app.route('/envom/health', methods=['GET'])
def health_check():
    """健康检查端点"""
    return jsonify({
        'status': 'healthy',
        'service': 'wechat-server',
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })


if __name__ == '__main__':
    from config.settings import ServerConfig

    logger.info("启动企业微信服务器...")
    logger.info(f"Token: {'已配置' if WeChatConfig.TOKEN else '未配置'}")
    logger.info(f"EncodingAESKey: {'已配置' if WeChatConfig.ENCODING_AES_KEY else '未配置'}")
    logger.info(f"CorpID: {'已配置' if WeChatConfig.CORP_ID else '未配置'}")

    app.run(
        host='0.0.0.0',
        port=ServerConfig.MCP_PORT,
        debug=WeChatConfig.DEBUG if hasattr(WeChatConfig, 'DEBUG') else False
    )
